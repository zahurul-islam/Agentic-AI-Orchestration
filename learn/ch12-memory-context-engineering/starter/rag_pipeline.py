# OrchestraKit · Chapter 12 — Memory & Context Engineering  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""RAG + context engineering — your turn.

Retrieval finds relevant chunks; *context engineering* decides which of them actually fit in a
finite prompt. You build the retrieve → **pack-to-budget** → ground pipeline: keep the
highest-scoring chunks until the token budget is spent, and drop the rest.

WHAT IS ALREADY DONE FOR YOU:
  • `CORPUS`, the `RAGRetriever` (chunk/embed/search), and `grounded_answer`.
  • `count_tokens` for measuring a chunk's size, and an offline echo `LLMClient`.

WHAT YOU IMPLEMENT (TODO 1–3):
  1. `build_retriever(docs)`              — index the corpus into a `RAGRetriever`.
  2. `pack_context(chunks, token_budget)` — keep top chunks until the budget is spent; return
                                             ``(included, dropped_count)``.
  3. `answer(query, ...)`                 — retrieve top-k, pack to budget, ground the answer.

    cd learn/ch12-memory-context-engineering && ./setup.sh && source .venv/bin/activate
    pytest tests        # red until the three TODOs are done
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


def build_retriever(docs: list[Document] = CORPUS) -> RAGRetriever:
    """TODO 1 — embed and index the corpus.

      • ``retriever = RAGRetriever()``;  ``retriever.index(docs)``;  return it.
    """
    raise NotImplementedError("TODO 1 — index the corpus into a RAGRetriever")


def pack_context(chunks: list[RetrievedChunk], *, token_budget: int) -> tuple[list[RetrievedChunk], int]:
    """TODO 2 — select chunks (highest score first) until the token budget is spent.

    `chunks` arrive pre-sorted by score. Walk them in order, summing ``count_tokens(chunk.text)``:
      • always keep the FIRST chunk (better one over-budget source than none);
      • stop as soon as adding the next chunk would push the total over ``token_budget``.
    Return ``(included, len(chunks) - len(included))``.
    """
    raise NotImplementedError("TODO 2 — greedily pack chunks into the token budget")


def answer(query: str, *, retriever: RAGRetriever | None = None, client: LLMClient | None = None,
           k: int = 3, token_budget: int = 1_000) -> dict:
    """TODO 3 — retrieve top-k, pack to budget, then ground the answer.

      • ``retriever = retriever or build_retriever()``
      • ``client = client or LLMClient(EchoProvider(prefix="grounded:"), model="echo")``
      • ``retrieved = retriever.retrieve(query, k=k)``
      • ``chunks, dropped = pack_context(retrieved, token_budget=token_budget)``
      • return ``{"sources": [c.source.split("#")[0] for c in chunks], "dropped": dropped,
                  "answer": grounded_answer(client, query, chunks)}``
    """
    raise NotImplementedError("TODO 3 — retrieve, pack to budget, and ground")


def main() -> None:  # pragma: no cover
    import sys

    query = " ".join(sys.argv[1:]) or "how does retrieval reduce hallucination?"
    out = answer(query)
    print(f"Q: {query}")
    print(f"retrieved: {out['sources']}  (dropped {out['dropped']} to fit budget)")
    print(f"A: {out['answer']}")


if __name__ == "__main__":
    main()
