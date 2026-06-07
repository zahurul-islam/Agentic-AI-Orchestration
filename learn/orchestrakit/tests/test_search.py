# OrchestraKit — package unit tests: offline web-search stub
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Coverage tests for the deterministic offline_search stub used by demo agents."""

from __future__ import annotations

from orchestrakit.search import offline_search


def test_known_keyword_returns_its_canned_snippets():
    results = offline_search("what is an agent")
    assert results == [
        "Agentic systems pair an LLM policy with tools and memory.",
        "Multi-agent orchestration routes work to specialized agents.",
    ]


def test_match_is_case_insensitive():
    assert offline_search("LangGraph basics") == offline_search("langgraph basics")
    assert offline_search("MEMORY systems")[0].startswith("Working memory")


def test_no_match_falls_back_to_default_snippets():
    results = offline_search("quantum gardening tips")
    assert results == [
        "No live web in offline mode; returning canned background snippets.",
        "Wire a real search API here for production use.",
    ]


def test_k_limits_the_number_of_returned_snippets():
    assert offline_search("agent", k=1) == [
        "Agentic systems pair an LLM policy with tools and memory."
    ]
    assert len(offline_search("memory", k=1)) == 1


def test_k_larger_than_available_returns_all_without_error():
    full = offline_search("agent")
    assert offline_search("agent", k=99) == full


def test_results_are_deterministic_across_repeated_calls():
    assert offline_search("langgraph") == offline_search("langgraph")


def test_first_matching_keyword_wins_and_default_is_never_a_keyword_match():
    # "default" appearing in the query must NOT short-circuit to the default bucket;
    # it is excluded from keyword matching, so this falls through to default anyway,
    # but a query that also contains a real keyword returns that keyword's snippets.
    results = offline_search("default agent behavior")
    assert results[0].startswith("Agentic systems")
