# OrchestraKit · Chapter 13 — Evaluating Agent Performance  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Evaluation with rule checkpoints AND an LLM-as-judge — your turn.

Rule checks (`contains`, `min_length`) catch what a predicate can express; "is this answer actually
helpful?" usually needs a model to grade it — **LLM-as-judge**. You build a judge checkpoint that
plugs into the same harness as the rule checks, then a suite that mixes both.

WHAT IS ALREADY DONE FOR YOU:
  • `target` (the system under test), the `_JUDGE_SYSTEM` prompt, and the eval harness
    (`Checkpoint`, `EvalCase`, `run_suite`, …) plus `contains` / `min_length`.
  • `ScriptedProvider`, so the judge is deterministic and offline.

WHAT YOU IMPLEMENT (TODO 1–3):
  1. `llm_judge(client, criterion, threshold)` — a Checkpoint whose predicate asks the model to
     score the output and passes iff score ≥ threshold (malformed verdict → fail, don't crash).
  2. `build_cases(judge_client)` — cases with rule checks PLUS an `llm_judge` checkpoint.
  3. `evaluate(target_fn, judge_client)` — default a deterministic judge, then `run_suite`.

    cd learn/ch13-evaluating-agent-performance && ./setup.sh && source .venv/bin/activate
    pytest tests        # red until the three TODOs are done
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


def target(prompt: str) -> EvalOutput:
    text = f"Hello — here is a concise note about {prompt}."
    return EvalOutput(text=text, tokens=len(text.split()))


_JUDGE_SYSTEM = ("You are a strict grader. Rate from 0.0 to 1.0 how well the ANSWER satisfies the "
                 "CRITERION. Reply with EXACTLY one line: 'SCORE: <number between 0.0 and 1.0>'.")


def llm_judge(client: LLMClient, criterion: str, *, threshold: float = 0.7) -> Checkpoint:
    """TODO 1 — build a Checkpoint backed by an LLM judge.

    Define an inner ``predicate(output: str) -> bool`` that:
      • asks the model: ``client.complete([Message.system(_JUDGE_SYSTEM),
        Message.user(f"CRITERION: {criterion}\\nANSWER: {output}")]).content``
      • parses the score with ``re.search(r"SCORE:\\s*([0-9]*\\.?[0-9]+)", verdict)``
      • returns ``bool(m) and float(m.group(1)) >= threshold``  (no match → False, never raise)
    Then return ``Checkpoint(f"llm_judge:{criterion}", predicate, kind="completion")``.
    """
    raise NotImplementedError("TODO 1 — return an LLM-as-judge Checkpoint")


def build_cases(judge_client: LLMClient) -> list[EvalCase]:
    """TODO 2 — define cases mixing rule checks and the judge.

    Return two `EvalCase`s; each should include at least one rule check (`contains`/`min_length`)
    AND an ``llm_judge(judge_client, "<criterion>")`` checkpoint.
    """
    raise NotImplementedError("TODO 2 — build cases that include an llm_judge checkpoint")


def evaluate(target_fn=target, *, judge_client: LLMClient | None = None) -> EvalReport:
    """TODO 3 — run the suite.

      • default ``judge_client`` to ``LLMClient(ScriptedProvider(["SCORE: 0.9"], loop=True), model="scripted")``
      • return ``run_suite(build_cases(judge_client), target_fn)``
    """
    raise NotImplementedError("TODO 3 — default the judge and run the suite")


def main() -> None:  # pragma: no cover
    report = evaluate()
    print(f"checkpoint score: {report.checkpoint_score:.2f}  pass rate: {report.pass_rate:.2f}")
    for result in report.results:
        print(f"  {result.case_id}: {'PASS' if result.passed else 'FAIL'} ({result.score:.2f})")


if __name__ == "__main__":
    main()
