# OrchestraKit · shared application tool — web search (offline stub)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A deterministic, offline stand-in for a web search tool.

Real agents call a live search API; that is non-deterministic and costs money, which makes tests
flaky. This stub returns canned snippets keyed by query terms so that any agent built on it — the
single-agent researcher (Chapter 4), the supervisor's web-research worker (Chapter 8), and so on —
runs identically every time, with no network and no API key. Swap `offline_search` for a real
backend (e.g. Tavily, Bing) in production; the agent code above it does not change.
"""

from __future__ import annotations

_OFFLINE_SNIPPETS: dict[str, list[str]] = {
    "agent": [
        "Agentic systems pair an LLM policy with tools and memory.",
        "Multi-agent orchestration routes work to specialized agents.",
    ],
    "langgraph": [
        "LangGraph models an agent application as a stateful graph.",
        "Conditional edges let an agent loop, branch, and hand off control.",
    ],
    "memory": [
        "Working memory holds the current task's observations across steps.",
        "Episodic memory persists facts for retrieval in later sessions.",
    ],
    "default": [
        "No live web in offline mode; returning canned background snippets.",
        "Wire a real search API here for production use.",
    ],
}


def offline_search(query: str, k: int = 3) -> list[str]:
    """Return up to ``k`` canned snippets for ``query`` (deterministic; offline)."""
    ql = query.lower()
    for key, snippets in _OFFLINE_SNIPPETS.items():
        if key != "default" and key in ql:
            return snippets[:k]
    return _OFFLINE_SNIPPETS["default"][:k]
