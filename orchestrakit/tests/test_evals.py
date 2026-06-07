# OrchestraKit — package unit tests: evals (checkpoints, harness scoring)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
from __future__ import annotations

from orchestrakit.evals.checks import (
    cites_sources,
    contains,
    grounded_in,
    min_length,
    no_forbidden,
    not_contains,
)
from orchestrakit.evals.harness import EvalCase, EvalOutput, run_suite


# --- checkpoints ----------------------------------------------------------------------------
def test_contains_and_not_contains():
    assert contains("hello").check("well hello there") is True
    assert contains("missing").check("nope") is False
    assert not_contains("bad").check("all good") is True


def test_min_length():
    assert min_length(3).check("abcd") is True
    assert min_length(10).check("short") is False


def test_grounded_in_and_no_forbidden():
    assert grounded_in(["paris", "london"]).check("the capital is Paris") is True
    assert no_forbidden(["lie", "fake"]).check("this is honest") is True
    assert no_forbidden(["lie"]).check("that is a lie") is False


def test_cites_sources_detects_citation_markers():
    assert cites_sources().check("as shown [1] and (rfc)") is True
    assert cites_sources().check("no citations here") is False


def test_a_broken_predicate_fails_the_checkpoint_rather_than_crashing():
    from orchestrakit.evals.checks import Checkpoint

    boom = Checkpoint("boom", lambda o: 1 / 0 > 0)  # predicate raises
    assert boom.check("x") is False  # treated as a failed checkpoint


# --- harness --------------------------------------------------------------------------------
def _target_ok(prompt: str) -> EvalOutput:
    return EvalOutput(text=f"Hello, here is a note about {prompt}.", tokens=8)


def test_run_suite_scores_a_passing_target():
    cases = [
        EvalCase(id="greet", input="agents", checkpoints=[contains("Hello"), min_length(5)]),
        EvalCase(id="topic", input="memory", checkpoints=[contains("memory")]),
    ]
    report = run_suite(cases, _target_ok)
    assert report.checkpoint_score == 1.0
    assert report.pass_rate == 1.0
    assert report.n == 2


def test_run_suite_catches_failures_and_reports_partial_scores():
    cases = [EvalCase(id="x", input="q", checkpoints=[contains("Hello"), contains("absent-token")])]
    report = run_suite(cases, _target_ok)
    assert 0.0 < report.checkpoint_score < 1.0  # one of two checkpoints failed
    assert report.pass_rate == 0.0  # the case as a whole did not fully pass


def test_grounding_failure_is_tracked_separately():
    cases = [
        EvalCase(id="g", input="q", checkpoints=[no_forbidden(["note"])])
    ]  # output contains "note"
    report = run_suite(cases, _target_ok)
    assert report.grounding_failure_rate > 0.0  # a GROUNDING checkpoint failed
