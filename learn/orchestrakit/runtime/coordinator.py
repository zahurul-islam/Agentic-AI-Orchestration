# OrchestraKit · Chapter 6 — Multi-Agent Systems Fundamentals
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Coordinator — assign roles, run agents in parallel, synthesize the results.

This is the leap from one agent to a *team*. A Coordinator does three things:

  1. PLAN      — decompose a task into independent, role-tagged subtasks (`Assignment`s).
  2. DISPATCH  — run a worker per assignment, all at once, each in its own isolated context.
  3. SYNTHESIZE — fold the workers' results into one answer.

The parallelism is real but humble: LLM calls are I/O-bound (you're waiting on a network round
trip), so we run the blocking worker calls in a thread pool via `asyncio.to_thread` and await them
together with `asyncio.gather`. Five workers that each take 0.3 s finish in ~0.3 s, not 1.5 s.

Why this is *safe*: every worker is a Chapter-5 `Subagent` with an isolated context — no shared
mutable state — so running them concurrently can't corrupt anything. Isolation made it correct;
concurrency makes it fast.

All three stages are injected (planner / worker_for / synthesizer), which keeps the Coordinator
general and trivially testable. `runtime/research.py` wires in sensible defaults for the
Research-to-Report app.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from orchestrakit.core.llm import Usage
from orchestrakit.runtime.subagent import Subagent


@dataclass(frozen=True, slots=True)
class Assignment:
    """A unit of work for one worker: a role and the subtask it should do."""

    role: str
    task: str


@dataclass(frozen=True, slots=True)
class WorkerResult:
    role: str
    task: str
    output: str
    usage: Usage = field(default_factory=Usage)


@dataclass(frozen=True, slots=True)
class CoordinatorResult:
    answer: str
    assignments: list[Assignment]
    results: list[WorkerResult]

    @property
    def total_usage(self) -> Usage:
        total = Usage()
        for r in self.results:
            total = total + r.usage
        return total


# Stage signatures (injected). Keeping them as plain callables makes testing a one-liner.
Planner = Callable[[str], list[Assignment]]
WorkerFor = Callable[[Assignment], Subagent]
Synthesizer = Callable[[str, "list[WorkerResult]"], str]


class Coordinator:
    def __init__(
        self,
        *,
        planner: Planner,
        worker_for: WorkerFor,
        synthesizer: Synthesizer,
        max_concurrency: int = 8,
    ) -> None:
        self.planner = planner
        self.worker_for = worker_for
        self.synthesizer = synthesizer
        self.max_concurrency = max_concurrency

    async def _run_one(self, assignment: Assignment, sem: asyncio.Semaphore) -> WorkerResult:
        async with sem:  # cap how many workers hit the provider at once
            subagent = self.worker_for(assignment)
            # The worker's provider call is blocking; run it off the event loop so siblings proceed.
            result = await asyncio.to_thread(subagent.run, assignment.task)
        return WorkerResult(assignment.role, assignment.task, result.output, result.usage)

    async def run(self, task: str) -> CoordinatorResult:
        assignments = self.planner(task)
        sem = asyncio.Semaphore(self.max_concurrency)
        results = await asyncio.gather(*(self._run_one(a, sem) for a in assignments))
        # gather preserves input order, so results align with assignments.
        answer = self.synthesizer(task, list(results))
        return CoordinatorResult(answer=answer, assignments=assignments, results=list(results))

    def run_sync(self, task: str) -> CoordinatorResult:
        """Convenience wrapper for non-async callers (CLIs, tests, sync endpoints)."""
        return asyncio.run(self.run(task))


# --- default stage builders ------------------------------------------------------------------


def angle_planner(angles: Sequence[str], role: str = "researcher") -> Planner:
    """A deterministic planner: investigate a fixed set of angles. No LLM needed, so the demo and
    tests run offline and produce a real multi-worker fan-out. Swap in an LLM planner for adaptive
    decomposition."""

    def plan(task: str) -> list[Assignment]:
        return [
            Assignment(role=f"{role}:{a}", task=f"Regarding '{task}', investigate: {a}.")
            for a in angles
        ]

    return plan
