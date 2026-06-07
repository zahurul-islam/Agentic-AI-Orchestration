# OrchestraKit · Chapter 13 — Evaluating Agent Performance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""The eval harness — run cases against a target, score checkpoints, aggregate metrics.

You can build agents; this lets you *measure* them, which is the difference between a demo and a
system you can improve. The harness scores four things the chapter cares about:

    task completion      — did every checkpoint pass? (case-level pass/fail)
    grounding failure    — did any GROUNDING checkpoint fail?
    cost                 — tokens + dollars
    latency              — wall-clock per case

The grounding failure rate is *not* a general hallucination detector: it is the fraction of cases in
which a GROUNDING checkpoint we wrote was violated (see Chapter 13, §13.3). A deprecated
``hallucination_rate``/``hallucinated`` alias is kept for back-compat with earlier chapters.

A *target* is any `Callable[[str], EvalOutput]` — wrap an engine, a RAG answerer, a LeadAgent,
whatever. The report is the same shape regardless, so you can compare targets head to head and track
a metric over time (regression testing for agents).
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from orchestrakit.evals.checks import GROUNDING, Checkpoint


@dataclass(frozen=True, slots=True)
class EvalOutput:
    """What a target returns for one case: the text plus its cost (if known)."""

    text: str
    tokens: int = 0
    cost: float = 0.0


@dataclass(frozen=True, slots=True)
class EvalCase:
    id: str
    input: str
    checkpoints: list[Checkpoint]
    category: str = "general"


@dataclass(frozen=True, slots=True)
class CaseResult:
    case_id: str
    output: str
    passed: bool  # all checkpoints passed
    score: float  # fraction of checkpoints passed
    failures: list[str]  # names of failed checkpoints
    grounding_failed: bool  # a GROUNDING checkpoint failed
    latency_s: float
    tokens: int
    cost: float

    @property
    def hallucinated(self) -> bool:
        """Deprecated alias for :attr:`grounding_failed` (kept for back-compat)."""
        return self.grounding_failed


@dataclass(frozen=True, slots=True)
class EvalReport:
    results: list[CaseResult] = field(default_factory=list)

    @property
    def n(self) -> int:
        return len(self.results)

    @property
    def pass_rate(self) -> float:
        return _mean(1.0 if r.passed else 0.0 for r in self.results)

    @property
    def checkpoint_score(self) -> float:
        return _mean(r.score for r in self.results)

    @property
    def grounding_failure_rate(self) -> float:
        return _mean(1.0 if r.grounding_failed else 0.0 for r in self.results)

    @property
    def hallucination_rate(self) -> float:
        """Deprecated alias for :attr:`grounding_failure_rate` (kept for back-compat)."""
        return self.grounding_failure_rate

    @property
    def avg_latency_s(self) -> float:
        return _mean(r.latency_s for r in self.results)

    @property
    def total_tokens(self) -> int:
        return sum(r.tokens for r in self.results)

    @property
    def total_cost(self) -> float:
        return sum(r.cost for r in self.results)

    def to_dict(self) -> dict:
        return {
            "n": self.n,
            "pass_rate": round(self.pass_rate, 4),
            "checkpoint_score": round(self.checkpoint_score, 4),
            "grounding_failure_rate": round(self.grounding_failure_rate, 4),
            "avg_latency_s": round(self.avg_latency_s, 4),
            "total_tokens": self.total_tokens,
            "total_cost": round(self.total_cost, 6),
            "cases": [
                {
                    "id": r.case_id,
                    "passed": r.passed,
                    "score": round(r.score, 3),
                    "grounding_failed": r.grounding_failed,
                    "failures": r.failures,
                    "latency_s": round(r.latency_s, 4),
                    "tokens": r.tokens,
                }
                for r in self.results
            ],
        }


def score_case(case: EvalCase, output: EvalOutput, latency_s: float) -> CaseResult:
    failures = [cp.name for cp in case.checkpoints if not cp.check(output.text)]
    total = len(case.checkpoints) or 1
    passed_names = {cp.name for cp in case.checkpoints} - set(failures)
    grounding_failed = any(cp.kind == GROUNDING and cp.name in failures for cp in case.checkpoints)
    return CaseResult(
        case_id=case.id,
        output=output.text,
        passed=not failures,
        score=len(passed_names) / total,
        failures=failures,
        grounding_failed=grounding_failed,
        latency_s=latency_s,
        tokens=output.tokens,
        cost=output.cost,
    )


def run_suite(cases: Sequence[EvalCase], target: Callable[[str], EvalOutput]) -> EvalReport:
    results: list[CaseResult] = []
    for case in cases:
        start = time.perf_counter()
        output = target(case.input)
        latency = time.perf_counter() - start
        results.append(score_case(case, output, latency))
    return EvalReport(results=results)


def _mean(values) -> float:
    vals = list(values)
    return sum(vals) / len(vals) if vals else 0.0
