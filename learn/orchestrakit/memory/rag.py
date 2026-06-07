# OrchestraKit · Chapter 12 — Memory & Context Engineering
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""RAG — Retrieval-Augmented Generation: ground answers in retrieved sources, not the model's guess.

An LLM answers from its frozen parametric memory, which is stale and can hallucinate. RAG fixes both
by *retrieving* relevant chunks from a corpus at query time and putting them in the prompt, so the
model answers from *your* data and can cite it. The pipeline:

    index:    documents -> chunks -> embeddings -> vector store
    retrieve: query -> embedding -> nearest chunks
    ground:   prompt the model with the chunks + "cite your sources" -> grounded answer

This is the single most effective technique for making agents factual, and it slots straight into
the Research-to-Report writer: instead of inventing facts, it writes from retrieved sources.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.message import Message
from orchestrakit.memory.embeddings import Embedder, HashingEmbedder
from orchestrakit.memory.vector_store import StoredItem, VectorStore


@dataclass(frozen=True, slots=True)
class Document:
    id: str
    text: str
    source: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    text: str
    source: str
    score: float


def chunk_text(text: str, *, words: int = 60, overlap: int = 10) -> list[str]:
    """Split text into ~`words`-word chunks with `overlap` words of context between them."""
    toks = text.split()
    if not toks:
        return []
    step = max(1, words - overlap)
    chunks = [" ".join(toks[i : i + words]) for i in range(0, len(toks), step)]
    return [c for c in chunks if c]


class RAGRetriever:
    def __init__(
        self,
        *,
        embedder: Embedder | None = None,
        store: VectorStore | None = None,
        chunk_words: int = 60,
        overlap: int = 10,
    ) -> None:
        self.embedder = embedder or HashingEmbedder()
        self.store = store or VectorStore()
        self.chunk_words = chunk_words
        self.overlap = overlap

    def index(self, documents: list[Document]) -> int:
        """Chunk, embed, and store documents. Returns the number of chunks added."""
        items: list[StoredItem] = []
        for doc in documents:
            for j, chunk in enumerate(
                chunk_text(doc.text, words=self.chunk_words, overlap=self.overlap)
            ):
                items.append(
                    StoredItem(
                        id=f"{doc.id}#{j}",
                        text=chunk,
                        vector=self.embedder.embed(chunk),
                        metadata={"source": doc.source or doc.id},
                    )
                )
        self.store.add_many(items)
        return len(items)

    def retrieve(self, query: str, k: int = 3) -> list[RetrievedChunk]:
        hits = self.store.search(self.embedder.embed(query), k=k)
        return [
            RetrievedChunk(
                text=h.item.text, source=h.item.metadata.get("source", h.item.id), score=h.score
            )
            for h in hits
            if h.score > 0
        ]


def grounded_answer(client: LLMClient, query: str, chunks: list[RetrievedChunk]) -> str:
    """Answer `query` using ONLY the retrieved chunks, with numbered source citations."""
    if not chunks:
        return "I don't have sources on that."
    sources = "\n".join(f"[{i + 1}] ({c.source}) {c.text}" for i, c in enumerate(chunks))
    messages = [
        Message.system(
            "Answer the question using ONLY the numbered sources. Cite them like [1]. "
            "If the sources don't cover it, say so."
        ),
        Message.user(f"Question: {query}\n\nSources:\n{sources}"),
    ]
    return client.complete(messages).content


# --- source-attribution checking (Section 12.5.6) ----------------------------------------------
_WORD = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    "a an and are as at be but by for from has have in into is it its of on or that the their "
    "this to was were will with".split()
)


def _content_words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOPWORDS}


@dataclass(frozen=True, slots=True)
class AttributionResult:
    """One claim sentence, the chunk index it cited, and whether that chunk supports it."""

    claim: str
    cited_index: int  # 1-based marker [i]; 0 means "no citation found"
    overlap: float  # Jaccard over content words with the cited chunk
    supported: bool


def verify_attribution(
    answer: str, chunks: list[RetrievedChunk], *, threshold: float = 0.2
) -> list[AttributionResult]:
    """Check, per claim, that each cited chunk lexically supports the sentence citing it.

    This is the deterministic, offline analogue of citation/grounding evaluation (Section 12.3.6).
    For every answer sentence carrying a marker ``[i]``, we require non-trivial token overlap
    (Jaccard over content words) between the sentence and chunk ``i``'s text. Lexical overlap is a
    *coarse proxy*: it catches a citation that points at an unrelated chunk, but it cannot detect
    semantic over-claiming the way a model-based judge (FActScore, RAGAS) can. A sentence whose
    marker indexes a nonexistent chunk is unsupported by construction.
    """
    results: list[AttributionResult] = []
    for sentence in re.split(r"(?<=[.!?])\s+", answer.strip()):
        markers = re.findall(r"\[(\d+)\]", sentence)
        if not markers:
            continue
        claim_words = _content_words(re.sub(r"\[\d+\]", "", sentence))
        for marker in markers:
            idx = int(marker)
            if not 1 <= idx <= len(chunks):
                results.append(AttributionResult(sentence.strip(), idx, 0.0, False))
                continue
            chunk_words = _content_words(chunks[idx - 1].text)
            union = claim_words | chunk_words
            overlap = len(claim_words & chunk_words) / len(union) if union else 0.0
            results.append(AttributionResult(sentence.strip(), idx, overlap, overlap >= threshold))
    return results
