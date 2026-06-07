# OrchestraKit · Chapter 12 — Memory & Context Engineering  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""RAG plus the engineering decision the chapter is named for: **fitting context to a budget**.

Retrieval finds the chunks most relevant to a query, but a real prompt has a finite token budget —
you cannot paste the whole corpus in. *Context engineering* is deciding what actually goes in: keep
the highest-scoring chunks, in score order, until the budget is spent, and drop the rest. Too small
a budget starves the model of evidence; too large wastes tokens and buries the signal ("lost in the
middle"). Here you build the retrieve → **pack-to-budget** → ground pipeline.

OrchestraKit supplies the retriever (chunk/embed/search) and `grounded_answer`; an echo client makes
the answer deterministic offline.

    python solution/rag_pipeline.py "how does retrieval reduce hallucination?"
"""

from __future__ import annotations

# --- make the shared OrchestraKit package importable when run directly (no install needed) ---
import sys as _sys
from pathlib import Path as _Path
_ork_root = next((p for p in _Path(__file__).resolve().parents if (p / "orchestrakit").is_dir()), None)
if _ork_root and str(_ork_root) not in _sys.path:
    _sys.path.insert(0, str(_ork_root))
# ----------------------------------------------------------------------------------------------

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.core.tokens import count_tokens
from orchestrakit.memory.rag import Document, RAGRetriever, RetrievedChunk, grounded_answer

CORPUS = [
    Document(id="langgraph", text=(
        "LangGraph models an agent application as a stateful graph; conditional edges let a "
        "supervisor route work to specialist agents and loop until done.")),
    Document(id="rag", text=(
        "Retrieval-augmented generation grounds an answer in retrieved documents, reducing "
        "hallucination by giving the model relevant context at query time.")),
    Document(id="memory", text=(
        "Working memory holds the current task's observations; episodic memory persists facts "
        "across sessions for later retrieval.")),
]


# region build
def build_retriever(docs: list[Document] = CORPUS) -> RAGRetriever:
    """Embed and index the corpus so it can be searched by semantic similarity."""
    retriever = RAGRetriever()
    retriever.index(docs)
    return retriever
# endregion


# region pack
def pack_context(chunks: list[RetrievedChunk], *, token_budget: int) -> tuple[list[RetrievedChunk], int]:
    """Select chunks to include in the prompt, highest score first, until the budget is spent.

    Returns ``(included, dropped_count)``. Chunks are assumed pre-sorted by score (the retriever
    returns them that way); we keep the most relevant ones and stop as soon as adding the next would
    blow the token budget — the core context-engineering trade-off, made explicit and testable.
    The top chunk is always kept (better one over-budget source than none)."""
    included: list[RetrievedChunk] = []
    used = 0
    for chunk in chunks:
        cost = count_tokens(chunk.text)
        if included and used + cost > token_budget:
            break                      # budget spent — drop this and everything lower-scored
        included.append(chunk)
        used += cost
    return included, len(chunks) - len(included)
# endregion


# region run
def answer(query: str, *, retriever: RAGRetriever | None = None, client: LLMClient | None = None,
           k: int = 3, token_budget: int = 1_000) -> dict:
    """Retrieve top-``k`` chunks, pack them into ``token_budget``, and produce a grounded answer."""
    retriever = retriever or build_retriever()
    client = client or LLMClient(EchoProvider(prefix="grounded:"), model="echo")
    retrieved = retriever.retrieve(query, k=k)
    chunks, dropped = pack_context(retrieved, token_budget=token_budget)
    return {
        "sources": [c.source.split("#")[0] for c in chunks],   # e.g. "rag#0" -> "rag"
        "dropped": dropped,
        "answer": grounded_answer(client, query, chunks),
    }
# endregion


def main() -> None:  # pragma: no cover
    import sys

    query = " ".join(sys.argv[1:]) or "how does retrieval reduce hallucination?"
    out = answer(query)
    print(f"Q: {query}")
    print(f"retrieved: {out['sources']}  (dropped {out['dropped']} to fit budget)")
    print(f"A: {out['answer']}")


if __name__ == "__main__":
    main()
