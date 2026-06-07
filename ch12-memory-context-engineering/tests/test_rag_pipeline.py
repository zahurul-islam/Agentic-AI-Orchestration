# OrchestraKit · Chapter 12 — Memory & Context Engineering
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 12 — retrieve → pack-to-budget → answer (deterministic, offline)."""

from __future__ import annotations

from rag_pipeline import answer, build_retriever, pack_context

from orchestrakit.memory.rag import RAGRetriever, RetrievedChunk


def test_retrieves_the_relevant_document():
    out = answer("how does retrieval reduce hallucination?")
    assert "rag" in out["sources"]             # the RAG document is the closest match


def test_produces_a_grounded_answer():
    out = answer("what is working memory?")
    assert out["answer"].strip()
    assert "memory" in out["sources"]


def test_build_retriever_indexes_the_corpus():
    retriever = build_retriever()
    assert isinstance(retriever, RAGRetriever)
    assert retriever.retrieve("agent graph", k=1)   # non-empty: something was indexed


# --- context engineering: packing to a token budget -----------------------------------------
def _chunks(n: int) -> list[RetrievedChunk]:
    # descending score; each ~10 tokens of text
    return [RetrievedChunk(text=("word " * 10).strip(), source=f"d{i}", score=1.0 - i * 0.1)
            for i in range(n)]


def test_pack_context_keeps_everything_under_a_generous_budget():
    included, dropped = pack_context(_chunks(3), token_budget=10_000)
    assert len(included) == 3 and dropped == 0


def test_pack_context_drops_lowest_scored_chunks_over_budget():
    included, dropped = pack_context(_chunks(3), token_budget=15)   # room for ~1 chunk
    assert len(included) == 1 and dropped == 2
    assert included[0].source == "d0"           # the highest-scored chunk is kept


def test_pack_context_always_keeps_the_top_chunk_even_if_it_alone_exceeds_budget():
    included, dropped = pack_context(_chunks(2), token_budget=1)   # tiny budget
    assert len(included) == 1                   # never return zero sources
    assert included[0].source == "d0"


def test_answer_reports_how_many_chunks_were_dropped_to_fit():
    out = answer("how does retrieval reduce hallucination?", k=3, token_budget=12)
    assert out["dropped"] >= 1                  # a tight budget forced some chunks out
    assert out["sources"]                       # but at least one source survived
