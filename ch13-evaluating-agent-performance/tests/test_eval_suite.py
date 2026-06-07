# OrchestraKit · Chapter 13 — Evaluating Agent Performance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 13 — rule checkpoints + an LLM-as-judge (deterministic, offline)."""

from __future__ import annotations

from eval_suite import build_cases, evaluate, llm_judge

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.evals.harness import EvalCase, EvalOutput


def _judge(score_line: str) -> LLMClient:
    return LLMClient(ScriptedProvider([score_line], loop=True), model="scripted")


# --- the LLM-as-judge checkpoint ------------------------------------------------------------
def test_judge_passes_when_score_clears_threshold():
    cp = llm_judge(_judge("SCORE: 0.9"), "on topic", threshold=0.7)
    assert cp.check("a fine answer") is True


def test_judge_fails_when_score_is_below_threshold():
    cp = llm_judge(_judge("SCORE: 0.3"), "on topic", threshold=0.7)
    assert cp.check("a weak answer") is False


def test_judge_fails_safely_on_unparseable_verdict():
    cp = llm_judge(_judge("I cannot grade this."), "on topic")
    assert cp.check("anything") is False        # no SCORE → treated as not good enough, no crash


# --- the suite, mixing rule checks and the judge --------------------------------------------
def test_suite_passes_with_a_lenient_judge():
    report = evaluate(judge_client=_judge("SCORE: 0.95"))
    assert report.checkpoint_score == 1.0
    assert len(report.results) == 2


def test_a_harsh_judge_lowers_the_score_even_when_rules_pass():
    # the target still satisfies the rule checks, but the judge rejects it → score drops below 1.0
    report = evaluate(judge_client=_judge("SCORE: 0.1"))
    assert report.checkpoint_score < 1.0


def test_a_failing_target_is_caught():
    report = evaluate(lambda prompt: EvalOutput(text="x"))   # too short, off-topic
    assert report.checkpoint_score < 1.0


def test_build_cases_includes_a_judge_checkpoint():
    cases = build_cases(_judge("SCORE: 0.9"))
    assert len(cases) == 2
    names = [cp.name for c in cases for cp in c.checkpoints]
    assert any(n.startswith("llm_judge:") for n in names)
