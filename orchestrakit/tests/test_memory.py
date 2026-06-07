# OrchestraKit — package unit tests: memory (chunking, RAG retriever, conversation memory)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
from __future__ import annotations

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.message import Message
from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.memory.rag import (
    Document,
    RAGRetriever,
    RetrievedChunk,
    chunk_text,
    grounded_answer,
    verify_attribution,
)
from orchestrakit.memory.short_term import ConversationMemory


def test_chunk_text_splits_with_overlap():
    words = " ".join(f"w{i}" for i in range(150))
    chunks = chunk_text(words, words=60, overlap=10)
    assert len(chunks) >= 2
    assert all(c for c in chunks)  # no empty chunks


def test_chunk_text_handles_empty():
    assert chunk_text("") == []


def _corpus() -> list[Document]:
    return [
        Document(
            id="rag", text="Retrieval-augmented generation grounds answers in retrieved documents."
        ),
        Document(id="memory", text="Working memory holds the current task's observations."),
    ]


def test_retriever_indexes_and_retrieves_the_relevant_chunk():
    r = RAGRetriever()
    n = r.index(_corpus())
    assert n >= 2
    hits = r.retrieve("how does retrieval ground answers?", k=2)
    assert hits and "rag" in hits[0].source
    assert hits[0].score > 0


def test_retrieved_chunks_are_sorted_by_descending_score():
    r = RAGRetriever()
    r.index(_corpus())
    hits = r.retrieve("memory observations", k=2)
    scores = [h.score for h in hits]
    assert scores == sorted(scores, reverse=True)


def test_grounded_answer_says_so_when_no_chunks():
    client = LLMClient(EchoProvider(), model="echo")
    assert "don't have sources" in grounded_answer(client, "q", []).lower()


def test_grounded_answer_emits_a_citation_marker_tied_to_a_source():
    r = RAGRetriever()
    r.index(_corpus())
    hits = r.retrieve("retrieval", k=1)
    # A scripted provider emits a real [1] marker so the citation path is exercised end-to-end —
    # EchoProvider would only echo the prompt and never produce a model-generated citation.
    client = LLMClient(
        ScriptedProvider(["Retrieval grounds answers in retrieved documents [1]."]),
        model="scripted",
    )
    answer = grounded_answer(client, "explain retrieval", hits)
    assert "[1]" in answer
    # the marker must map onto an actually-retrieved source, not a phantom index
    results = verify_attribution(answer, hits)
    assert results and results[0].cited_index == 1
    assert results[0].supported  # cited chunk lexically supports the claim


# --- source attribution (Section 12.5.6) ----------------------------------------------------
def _attr_chunks() -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            text="Retrieval-augmented generation grounds answers in retrieved documents.",
            source="rag",
            score=0.9,
        ),
        RetrievedChunk(
            text="Working memory holds the current task's observations within the window.",
            source="memory",
            score=0.5,
        ),
    ]


def test_verify_attribution_accepts_a_supported_citation():
    chunks = _attr_chunks()
    answer = "Retrieval grounds answers in retrieved documents [1]."
    results = verify_attribution(answer, chunks)
    assert len(results) == 1
    assert results[0].cited_index == 1 and results[0].supported


def test_verify_attribution_flags_a_citation_that_does_not_support_the_claim():
    chunks = _attr_chunks()
    # The sentence is about caching but cites the retrieval chunk [1]: lexically unsupported.
    answer = "Distributed caching speeds up disk throughput on busy clusters [1]."
    results = verify_attribution(answer, chunks)
    assert results and not results[0].supported


def test_verify_attribution_flags_a_marker_pointing_at_a_nonexistent_chunk():
    chunks = _attr_chunks()
    answer = "Retrieval grounds answers in retrieved documents [9]."
    results = verify_attribution(answer, chunks)
    assert results and results[0].cited_index == 9 and not results[0].supported


# --- working memory -------------------------------------------------------------------------
def test_conversation_memory_keeps_a_bounded_window():
    mem = ConversationMemory(max_turns=3)
    for i in range(5):
        mem.add(Message.user(f"m{i}"))
    recent = mem.recent()
    assert len(recent) == 3  # bounded
    assert recent[-1].content == "m4"  # newest retained


def test_conversation_memory_overflow_tracks_dropped_turns():
    mem = ConversationMemory(max_turns=2)
    for i in range(5):
        mem.add(Message.user(f"m{i}"))
    assert len(mem.overflow()) >= 1  # turns fell out of the window
