# OrchestraKit · Chapter 12 — Memory & Context Engineering
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`rag-demo` — index a small corpus, retrieve, and ground an answer (offline).

Shows the RAG pipeline end to end: documents -> chunks -> vector store -> retrieve top-k for a
query -> grounded answer with citations. Also demonstrates short-term ConversationMemory windowing.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.message import Message
from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.memory import ConversationMemory, Document, RAGRetriever, grounded_answer

_CORPUS = [
    Document(
        "d1",
        "Tokamaks confine plasma with magnetic fields in a torus shape. ITER is the "
        "largest tokamak under construction, aiming for net energy gain.",
        source="fusion-basics",
    ),
    Document(
        "d2",
        "Stellarators twist the magnetic field with shaped coils, trading build "
        "complexity for steadier confinement. Wendelstein 7-X is the leading example.",
        source="stellarators",
    ),
    Document(
        "d3",
        "Fusion economics hinge on capital cost, plant availability, and tritium fuel "
        "supply. Private firms raised billions betting on faster timelines.",
        source="economics",
    ),
]


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    question = " ".join(args) or "What drives the economics of fusion power?"

    retriever = RAGRetriever()
    n = retriever.index(_CORPUS)
    print(
        f"indexed {n} chunks from {len(_CORPUS)} documents (store size: {len(retriever.store)})\n"
    )

    chunks = retriever.retrieve(question, k=2)
    print(f"Q: {question}")
    print("retrieved (most similar first):")
    for c in chunks:
        print(f"  [{c.score:.3f}] ({c.source}) {c.text[:70]}...")

    client = LLMClient(EchoProvider(prefix="grounded:"), model="echo")
    print(f"\ngrounded answer:\n  {grounded_answer(client, question, chunks).splitlines()[0]}")

    # Short-term memory windowing.
    mem = ConversationMemory(max_turns=2)
    for t in ["hi", "tell me about ITER", "and stellarators?", "summarize"]:
        mem.add(Message.user(t))
    print(
        f"\nConversationMemory(max_turns=2): keeps {len(mem.recent())} of {len(mem)} turns "
        f"-> {[m.content for m in mem.recent()]}"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
