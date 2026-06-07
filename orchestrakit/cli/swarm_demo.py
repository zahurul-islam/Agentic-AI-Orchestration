# OrchestraKit · Chapter 7 — Swarm AI Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`swarm-demo` — apply the three-tier decision framework, offline.

It runs the `assess_tier` heuristic over a few example tasks (so you can see WHICH tier each kind
of task lands in and why), then shows a swarm voting on candidate answers.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from orchestrakit.runtime.subagent import Subagent
from orchestrakit.runtime.swarm import Swarm, Tier, assess_tier, majority_vote

_EXAMPLES = [
    "What is 24 * 7 + 3?",
    "Compare tokamak vs stellarator fusion reactors.",
    "Brainstorm as many monetization ideas as possible for a fusion startup.",
    (
        "Write a comprehensive report on the global fusion industry covering history, key players, "
        "funding, technical approaches, regulatory landscape, and a 10-year outlook with risks."
    ),
]


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    tasks = [" ".join(args)] if args else _EXAMPLES

    print("Three-tier decision framework (assess_tier)")
    print("=" * 64)
    for task in tasks:
        tier, reason = assess_tier(task)
        label = {Tier.SKILL: "TIER 1 SKILL", Tier.TEAM: "TIER 2 TEAM ", Tier.SWARM: "TIER 3 SWARM"}[
            tier
        ]
        short = task if len(task) <= 56 else task[:53] + "..."
        print(f"  [{label}]  {short}")
        print(f"               why: {reason}")
    print()

    # A tiny swarm voting on candidate answers (scripted, offline).
    print("Swarm consensus (best-of-N by majority vote)")
    print("=" * 64)
    candidates = [
        "Tokamaks lead today.",
        "Tokamaks lead today.",
        "Stellarators win.",
        "Tokamaks lead today.",
        "Unsure.",
    ]
    swarm = Swarm(
        worker_for=lambda i: Subagent(f"w{i}", runner=lambda t, i=i: candidates[i]),
        size=len(candidates),
        aggregator=majority_vote,
    )
    result = swarm.run_sync("Which fusion design leads today?")
    print(f"  candidates: {result.candidates}")
    print(f"  consensus : {result.answer!r}  (most common of {len(result.candidates)})")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
