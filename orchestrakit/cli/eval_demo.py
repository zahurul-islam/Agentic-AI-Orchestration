# OrchestraKit · Chapter 13 — Evaluating Agent Performance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`eval-demo` — run the Research-to-Report eval suite, print the scorecard, and gate CI (offline).

This is the **CI-gating runner** of Chapter 13. It prints a scorecard and then *fails the build* —
returns a nonzero exit code — when the pass rate drops below a configurable gate, so a quality
regression becomes a red CI run instead of a silent degradation. Wire it into CI as a step, e.g.::

    # .github/workflows/evals.yml (excerpt)
    - run: python -m orchestrakit.cli.eval_demo native_graph

The gate defaults to ``MIN_PASS_RATE`` and can be overridden with ``--min-pass-rate <fraction>`` or
the ``ORK_EVAL_MIN_PASS_RATE`` environment variable. Tighten it as the suite grows; a production
runner would instead diff against a checked-in baseline and fail on a drop beyond the standard error.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence

from orchestrakit.evals.research_suite import run_default

# Baseline gate for the deliberately-imperfect teaching suite (50% pass by design).
MIN_PASS_RATE = 0.5


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    min_pass_rate = float(os.environ.get("ORK_EVAL_MIN_PASS_RATE", MIN_PASS_RATE))
    if "--min-pass-rate" in args:
        i = args.index("--min-pass-rate")
        min_pass_rate = float(args[i + 1])
        del args[i : i + 2]

    engine = args[0] if args else "native_graph"
    report = run_default(engine)

    print(f"Eval scorecard  (engine={engine}, {report.n} cases)")
    print("=" * 60)
    print(f"  pass rate             : {report.pass_rate:.0%}")
    print(f"  checkpoint score      : {report.checkpoint_score:.0%}")
    print(f"  grounding failure rate: {report.grounding_failure_rate:.0%}")
    print(f"  avg latency           : {report.avg_latency_s * 1000:.1f} ms")
    print(f"  total tokens          : {report.total_tokens}   cost: ${report.total_cost:.4f}")
    print("-" * 60)
    for r in report.results:
        mark = "PASS" if r.passed else "FAIL"
        note = "  <- grounding failure" if r.grounding_failed else ""
        print(f"  [{mark}] {r.case_id:<24} score={r.score:.0%} failures={r.failures}{note}")

    # The CI gate: convert a regression below the threshold into a failed build.
    if report.pass_rate < min_pass_rate:
        print(
            f"\nGATE FAIL: pass rate {report.pass_rate:.0%} < gate {min_pass_rate:.0%}",
            file=sys.stderr,
        )
        return 1
    print(f"\nGATE OK: pass rate {report.pass_rate:.0%} >= gate {min_pass_rate:.0%}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
