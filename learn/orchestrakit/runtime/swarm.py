# OrchestraKit · Chapter 7 — Swarm AI Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Swarm AI and the three-tier decision framework.

The hype says "use a swarm of agents." The engineering reality is: **most tasks don't need one.**
Spinning up 50 agents for a question one skill could answer is slow, expensive, and harder to debug.
The valuable skill is choosing the *right amount* of orchestration. This module encodes that choice.

Three tiers, cheapest first:

    TIER 1 — SKILL    : one capable agent picks one skill. Fast, cheap. (Chapter 4 LeadAgent.)
    TIER 2 — TEAM     : decompose into a few specialized workers, run in parallel, synthesize.
                        For multi-faceted tasks with known structure. (Chapter 6 Coordinator.)
    TIER 3 — SWARM    : many homogeneous workers explore in parallel; aggregate by vote/judge.
                        For hard, open-ended, or robustness-critical tasks where breadth wins.

A `Swarm` is genuinely different from a `Coordinator`: a Coordinator assigns *different* roles and
*combines* their distinct outputs; a Swarm runs *many* attempts at the *same* problem and *selects*
among them (consensus / best-of-N). Breadth and redundancy, not division of labor.

`SwarmController` ties it together with **escalation**: assess the task to pick a starting tier, run
it, and if the result fails a quality bar, escalate to the next tier. You pay for big orchestration
only when the cheap path wasn't good enough.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import IntEnum

from orchestrakit.runtime.subagent import Subagent


class Tier(IntEnum):
    SKILL = 1
    TEAM = 2
    SWARM = 3


# --- the decision framework ------------------------------------------------------------------

_SWARM_SIGNALS = (
    "brainstorm",
    "all possible",
    "exhaustive",
    "comprehensive",
    "best of",
    "as many",
    "every option",
    "ideas for",
    "generate options",
)
_TEAM_SIGNALS = (
    "compare",
    " vs ",
    "report on",
    "research",
    "pros and cons",
    "overview of",
    "analyze",
    "survey",
    "landscape",
)


def assess_tier(task: str) -> tuple[Tier, str]:
    """A deterministic, explainable heuristic that maps a task to a starting tier.

    This is intentionally simple and offline — a transparent rule of thumb you can read, audit, and
    apply yourself. Swap in an LLM classifier when your task distribution outgrows these rules.
    """
    t = task.lower()
    if any(s in t for s in _SWARM_SIGNALS):
        return Tier.SWARM, "open-ended / breadth-seeking phrasing -> explore many candidates"
    questions = task.count("?")
    if questions >= 2 or any(s in t for s in _TEAM_SIGNALS) or len(task.split()) > 40:
        return Tier.TEAM, "multi-faceted -> decompose into specialist roles"
    return Tier.SKILL, "single, well-scoped ask -> one skill is enough"


# --- the swarm -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SwarmRunResult:
    answer: str
    candidates: list[str] = field(default_factory=list)


def majority_vote(task: str, candidates: Sequence[str]) -> str:
    """Consensus: return the most common candidate (ties broken by first occurrence)."""
    norm = [c.strip() for c in candidates if c.strip()]
    if not norm:
        return ""
    return Counter(norm).most_common(1)[0][0]


class Swarm:
    """Run `size` homogeneous workers on the same task in parallel, then aggregate their answers."""

    def __init__(
        self,
        *,
        worker_for: Callable[[int], Subagent],
        size: int = 5,
        aggregator: Callable[[str, list[str]], str] = majority_vote,
        max_concurrency: int = 8,
    ) -> None:
        self.worker_for = worker_for
        self.size = size
        self.aggregator = aggregator
        self.max_concurrency = max_concurrency

    async def _run_one(self, i: int, task: str, sem: asyncio.Semaphore) -> str:
        async with sem:
            worker = self.worker_for(i)
            result = await asyncio.to_thread(worker.run, task)
        return result.output

    async def run(self, task: str) -> SwarmRunResult:
        sem = asyncio.Semaphore(self.max_concurrency)
        candidates = await asyncio.gather(*(self._run_one(i, task, sem) for i in range(self.size)))
        answer = self.aggregator(task, list(candidates))
        return SwarmRunResult(answer=answer, candidates=list(candidates))

    def run_sync(self, task: str) -> SwarmRunResult:
        return asyncio.run(self.run(task))


# --- the controller (escalation) -------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class SwarmResult:
    answer: str
    tier: Tier  # the tier that produced the final answer
    start_tier: Tier  # where assessment started
    tiers_tried: list[Tier]
    reason: str = ""  # why the starting tier was chosen


def default_quality(task: str, answer: str) -> bool:
    """A cheap quality bar for escalation: a non-empty, non-error, substantive answer."""
    a = (answer or "").strip()
    return len(a) >= 12 and not a.lower().startswith("error")


class SwarmController:
    """Route a task to the cheapest tier that clears the quality bar, escalating if needed."""

    def __init__(
        self,
        *,
        skill_handler: Callable[[str], str],
        team_handler: Callable[[str], str],
        swarm_handler: Callable[[str], str],
        assess: Callable[[str], tuple[Tier, str]] = assess_tier,
        quality: Callable[[str, str], bool] = default_quality,
        max_tier: Tier = Tier.SWARM,
    ) -> None:
        self._handlers = {
            Tier.SKILL: skill_handler,
            Tier.TEAM: team_handler,
            Tier.SWARM: swarm_handler,
        }
        self.assess = assess
        self.quality = quality
        self.max_tier = max_tier

    def run(self, task: str) -> SwarmResult:
        start, reason = self.assess(task)
        order = [t for t in (Tier.SKILL, Tier.TEAM, Tier.SWARM) if start <= t <= self.max_tier]
        tried: list[Tier] = []
        answer, tier = "", start
        for tier in order:
            tried.append(tier)
            answer = self._handlers[tier](task)
            if self.quality(task, answer):
                break  # cheapest acceptable tier wins
        return SwarmResult(
            answer=answer, tier=tier, start_tier=start, tiers_tried=tried, reason=reason
        )
