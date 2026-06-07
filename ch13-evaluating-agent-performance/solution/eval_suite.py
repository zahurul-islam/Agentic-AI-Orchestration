# OrchestraKit · Chapter 13 — Evaluating Agent Performance  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Evaluation with rule checkpoints AND an **LLM-as-judge**.

Rule-based checkpoints (`contains`, `min_length`, `grounded_in`) catch what you can express as a
predicate — but "is this answer actually *helpful* and on-topic?" usually cannot be reduced to a
substring match. The standard answer is **LLM-as-judge**: a model grades the output against a
criterion and returns a score. You build a judge checkpoint that plugs into the same harness as the
rule checks, so a suite can mix cheap deterministic gates with a graded judgment.

Judging with a real model is non-deterministic, so the tests drive the judge with a `ScriptedProvider`
— the same trick used throughout the book — making the whole suite reproducible and offline.

    python solution/eval_suite.py
"""

from __future__ import annotations

import re

# --- make the shared OrchestraKit package importable when run directly (no install needed) ---
import sys as _sys
from pathlib import Path as _Path
_ork_root = next((p for p in _Path(__file__).resolve().parents if (p / "orchestrakit").is_dir()), None)
if _ork_root and str(_ork_root) not in _sys.path:
    _sys.path.insert(0, str(_ork_root))
# ----------------------------------------------------------------------------------------------

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.message import Message
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.evals.checks import Checkpoint, contains, min_length
from orchestrakit.evals.harness import EvalCase, EvalOutput, EvalReport, run_suite


# The system under test — a tiny deterministic "agent" so the suite is reproducible.
def target(prompt: str) -> EvalOutput:
    text = f"Hello — here is a concise note about {prompt}."
    return EvalOutput(text=text, tokens=len(text.split()))


# region judge
_JUDGE_SYSTEM = ("You are a strict grader. Rate from 0.0 to 1.0 how well the ANSWER satisfies the "
                 "CRITERION. Reply with EXACTLY one line: 'SCORE: <number between 0.0 and 1.0>'.")


def llm_judge(client: LLMClient, criterion: str, *, threshold: float = 0.7) -> Checkpoint:
    """Build a checkpoint that PASSES when an LLM judge scores the output ≥ ``threshold``.

    The predicate sends the output + criterion to the model, parses the ``SCORE:`` it returns, and
    compares against the threshold. A missing or malformed score fails the checkpoint (it does not
    crash) — an unparseable judgment is treated as "not good enough", the safe default."""

    def predicate(output: str) -> bool:
        verdict = client.complete([
            Message.system(_JUDGE_SYSTEM),
            Message.user(f"CRITERION: {criterion}\nANSWER: {output}"),
        ]).content
        m = re.search(r"SCORE:\s*([0-9]*\.?[0-9]+)", verdict)
        return bool(m) and float(m.group(1)) >= threshold

    return Checkpoint(f"llm_judge:{criterion}", predicate, kind="completion")
# endregion


# region build
def build_cases(judge_client: LLMClient) -> list[EvalCase]:
    """Define what 'good' means: cheap rule checks PLUS a graded LLM-as-judge checkpoint."""
    return [
        EvalCase(id="greets", input="agents",
                 checkpoints=[contains("Hello"), min_length(5),
                              llm_judge(judge_client, "the answer is friendly and on-topic")]),
        EvalCase(id="on-topic", input="memory",
                 checkpoints=[contains("memory"),
                              llm_judge(judge_client, "the answer addresses the requested topic")]),
    ]
# endregion


# region run
def evaluate(target_fn=target, *, judge_client: LLMClient | None = None) -> EvalReport:
    """Run all cases through ``target_fn`` and return the scored report.

    The judge defaults to a deterministic scripted grader (always 0.9) so the suite is offline and
    reproducible; pass a real-model client to grade for real."""
    judge_client = judge_client or LLMClient(
        ScriptedProvider(["SCORE: 0.9"], loop=True), model="scripted")
    return run_suite(build_cases(judge_client), target_fn)
# endregion


def main() -> None:  # pragma: no cover
    report = evaluate()
    print(f"checkpoint score: {report.checkpoint_score:.2f}  pass rate: {report.pass_rate:.2f}")
    for result in report.results:
        print(f"  {result.case_id}: {'PASS' if result.passed else 'FAIL'} ({result.score:.2f})"
              + (f"  failed={result.failures}" if result.failures else ""))


if __name__ == "__main__":
    main()
