# OrchestraKit · Chapters 8–10 — Framework engines (LangGraph / CrewAI / AutoGen)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Shared research-flow building blocks, engine-agnostic.

Both the native-graph engine and the LangGraph engine express the SAME three steps — plan, research,
synthesize — plus a quality gate that can loop synthesis. Rather than duplicate that logic in each
engine, we factor the *step functions* here. Each engine just wires these steps into its own graph
API. This is what keeps the two engines provably equivalent: they run identical step code.

Each step takes the shared state dict and returns a partial update (the LangGraph/our-graph
convention), so the same functions drop into either engine unchanged.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from orchestrakit.core.llm import LLMClient
from orchestrakit.runtime.coordinator import Assignment
from orchestrakit.runtime.research import (
    DEFAULT_ANGLES,
    default_client_factory,
    llm_synthesizer,
    llm_worker_factory,
)

State = dict[str, Any]

# A synthesized report shorter than this (chars) trips one revision pass — demonstrates the
# conditional/retry edge. Kept small so the offline echo flow exercises it deterministically.
_MIN_REPORT_CHARS = 40
_MAX_REVISIONS = 1


class ResearchFlow:
    """Bundles the plan/research/synthesize step functions over a shared client factory."""

    def __init__(
        self, *, angles=DEFAULT_ANGLES, make_client: Callable[[], LLMClient] | None = None
    ):
        self.angles = list(angles)
        self.make_client = make_client or default_client_factory()
        self.worker_for = llm_worker_factory(self.make_client)
        self.synthesize_with = llm_synthesizer(self.make_client())

    # --- node: PLAN ------------------------------------------------------------------------
    def plan(self, state: State) -> State:
        topic = state["topic"]
        assignments = [
            Assignment(role=f"researcher:{a}", task=f"Regarding '{topic}', investigate: {a}.")
            for a in self.angles
        ]
        return {"assignments": [(a.role, a.task) for a in assignments]}

    # --- node: RESEARCH (fan-out) ----------------------------------------------------------
    def research(self, state: State) -> State:
        sections: list[tuple[str, str]] = []
        tokens = 0
        for role, task in state["assignments"]:
            sub = self.worker_for(Assignment(role=role, task=task))
            result = sub.run(task)
            sections.append((role, result.output))
            tokens += result.usage.total_tokens
        return {"sections": sections, "tokens": state.get("tokens", 0) + tokens}

    # --- node: SYNTHESIZE ------------------------------------------------------------------
    def synthesize(self, state: State) -> State:
        from orchestrakit.runtime.coordinator import WorkerResult

        results = [WorkerResult(role, "", out) for role, out in state["sections"]]
        report = self.synthesize_with(state["topic"], results)
        return {"report": report, "revisions": state.get("revisions", 0) + 1}

    # --- conditional router: quality gate --------------------------------------------------
    def quality_route(self, state: State) -> str:
        """Loop back for one more synthesis pass if the report looks too thin; else finish."""
        report = state.get("report", "")
        if len(report) < _MIN_REPORT_CHARS and state.get("revisions", 0) <= _MAX_REVISIONS:
            return "retry"
        return "done"
