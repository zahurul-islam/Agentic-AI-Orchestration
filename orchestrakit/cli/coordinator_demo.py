# OrchestraKit · Chapter 6 — Multi-Agent Systems Fundamentals
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`coordinator-demo` — watch a team of researchers run in parallel, offline.

It plans a topic into 4 research angles, runs one isolated worker per angle, and synthesizes a
report. Each worker has a simulated 0.3s latency so you can SEE the parallel speedup: four workers
finish in ~0.3s wall-clock, not ~1.2s.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Sequence

from orchestrakit.runtime.research import build_research_coordinator


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    topic = " ".join(args) or "the economics of fusion power"
    latency = 0.3

    coord = build_research_coordinator(latency=latency)

    start = time.perf_counter()
    result = coord.run_sync(topic)
    elapsed = time.perf_counter() - start

    n = len(result.assignments)
    print(f"Topic: {topic}\n")
    print(f"Planned {n} role assignments, run in parallel:")
    for a in result.assignments:
        print(f"  - {a.role}")
    print()
    print(
        f"wall-clock: {elapsed:.2f}s   (sequential would be ~{n * latency:.2f}s "
        f"at {latency}s/worker)"
    )
    print(f"workers' total tokens (isolated): {result.total_usage.total_tokens}")
    print("\n--- synthesized report (first lines) ---")
    print("\n".join(result.answer.splitlines()[:6]))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
