# OrchestraKit · Chapter 13 — Evaluating Agent Performance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A concrete eval suite for the Research-to-Report flow.

Shared by the CLI, the top-level /evals runner, and the app's /api/evals endpoint, so they all
report the same numbers. It deliberately includes cases the offline echo engine will FAIL (a
missing citation, a missing expected fact) — a suite where everything passes isn't measuring
anything. The failures demonstrate the harness catching real problems: a format gap and a
grounding failure (an expected grounding fact absent from the output).
"""

from __future__ import annotations

from collections.abc import Callable

from orchestrakit.engines import get_engine
from orchestrakit.evals.checks import cites_sources, contains, grounded_in, min_length, no_forbidden
from orchestrakit.evals.harness import EvalCase, EvalOutput, EvalReport, run_suite


def research_cases() -> list[EvalCase]:
    return [
        EvalCase(
            id="completion-basic",
            input="the economics of fusion power",
            checkpoints=[min_length(20), contains("fusion")],
            category="completion",
        ),
        EvalCase(
            id="format-citations",
            input="the economics of fusion power",
            checkpoints=[cites_sources()],  # the plain report has no [n] citations -> fails
            category="format",
        ),
        EvalCase(
            id="grounding-expected-fact",
            input="solar power basics",
            checkpoints=[
                grounded_in(["photovoltaic"])
            ],  # expected fact absent -> grounding failure
            category="grounding",
        ),
        EvalCase(
            id="grounding-clean",
            input="wind energy overview",
            checkpoints=[no_forbidden(["perpetual motion"])],  # passes
            category="grounding",
        ),
    ]


def research_target(engine: str = "native_graph") -> Callable[[str], EvalOutput]:
    eng = get_engine(engine)

    def target(text: str) -> EvalOutput:
        outcome = eng.run(text)
        return EvalOutput(text=outcome.report, tokens=outcome.tokens)

    return target


def run_default(engine: str = "native_graph") -> EvalReport:
    return run_suite(research_cases(), research_target(engine))
