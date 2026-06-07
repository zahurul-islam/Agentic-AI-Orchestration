# OrchestraKit — package unit tests: research eval suite (Chapter 13)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Pins the *intended teaching behaviour* of the Research-to-Report eval suite.

The suite is deliberately imperfect: of its four cases, two pass and two fail (a missing-citation
format gap and a missing-fact hallucination). A green-everywhere suite measures nothing, so these
tests assert the known ~50% pass rate and ~25% grounding-failure rate rather than treating any
failure as a regression.
"""

from __future__ import annotations

from orchestrakit.evals.harness import EvalReport
from orchestrakit.evals.research_suite import research_cases, run_default


def test_research_cases_has_the_expected_four_cases():
    cases = research_cases()
    assert len(cases) == 4
    ids = {c.id for c in cases}
    assert ids == {
        "completion-basic",
        "format-citations",
        "grounding-expected-fact",
        "grounding-clean",
    }
    # categories span completion / format / grounding
    assert {c.category for c in cases} == {"completion", "format", "grounding"}


def test_run_default_returns_a_report_of_the_right_size():
    report = run_default()
    assert isinstance(report, EvalReport)
    assert report.n == 4
    assert len(report.results) == 4


def test_pass_rate_is_exactly_one_half():
    # Two of four cases pass by design (completion-basic, grounding-clean).
    report = run_default()
    assert report.pass_rate == 0.5
    passed = sum(1 for r in report.results if r.passed)
    failed = sum(1 for r in report.results if not r.passed)
    assert passed == 2
    assert failed == 2


def test_grounding_failure_rate_is_nonzero_and_one_quarter():
    # Exactly one case (grounding-expected-fact) is a grounding failure.
    report = run_default()
    assert report.grounding_failure_rate > 0.0
    assert report.grounding_failure_rate == 0.25
    grounding_failed = [r.case_id for r in report.results if r.grounding_failed]
    assert grounding_failed == ["grounding-expected-fact"]
    # the deprecated alias still mirrors the new name (back-compat).
    assert report.hallucination_rate == report.grounding_failure_rate


def test_the_known_failing_cases_are_the_format_and_grounding_ones():
    report = run_default()
    failing = {r.case_id for r in report.results if not r.passed}
    assert failing == {"format-citations", "grounding-expected-fact"}
    by_id = {r.case_id: r for r in report.results}
    assert "cites_sources" in by_id["format-citations"].failures
    assert by_id["grounding-expected-fact"].grounding_failed is True


def test_report_is_internally_consistent():
    report = run_default()
    passed = sum(1 for r in report.results if r.passed)
    failed = sum(1 for r in report.results if not r.passed)
    assert passed + failed == report.n
    # checkpoint_score sits between 0 and 1 and equals the per-case mean.
    assert 0.0 <= report.checkpoint_score <= 1.0
    expected_score = sum(r.score for r in report.results) / report.n
    assert report.checkpoint_score == expected_score
    # every result exposes the documented fields with sane values.
    for r in report.results:
        assert r.latency_s >= 0.0
        assert 0.0 <= r.score <= 1.0
        assert r.passed == (not r.failures)


def test_to_dict_summary_matches_the_report_properties():
    report = run_default()
    d = report.to_dict()
    assert d["n"] == 4
    assert d["pass_rate"] == 0.5
    assert d["grounding_failure_rate"] == 0.25
    assert len(d["cases"]) == 4
