# OrchestraKit · Chapter 14 — Production Foundations
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`ops-demo` — production concerns, offline: tracing, failure recovery, and the job queue."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Sequence

from orchestrakit.obs.tracing import Tracer
from orchestrakit.runtime.jobs import JobQueue
from orchestrakit.runtime.recovery import CircuitBreaker, CircuitOpenError, resilient_gather


async def _ok(i: int) -> str:
    return f"worker-{i} ok"


async def _boom(i: int) -> str:
    raise RuntimeError(f"worker-{i} failed")


async def _demo() -> None:
    # 1) Tracing — nested spans with durations.
    tr = Tracer()
    with tr.span("research", topic="fusion"):
        with tr.span("plan"):
            pass
        with tr.span("synthesize"):
            pass
    print("Tracing (spans):")
    for s in tr.spans():
        indent = "    " if s.parent_id else "  "
        print(f"{indent}{s.name:<12} {s.duration_ms:.2f} ms")

    # 2) Failure recovery — one worker fails, the batch survives.
    results, errors = await resilient_gather([_ok(1), _boom(2), _ok(3), _ok(4)])
    print(
        f"\nResilient gather: {len(results)} succeeded, {len(errors)} failed "
        f"-> {results}  (errors: {[str(e) for e in errors]})"
    )

    # 3) Circuit breaker — opens after repeated failures, then fails fast.
    cb = CircuitBreaker(fail_max=2)

    def flaky():
        raise RuntimeError("provider down")

    for attempt in range(1, 5):
        try:
            cb.call(flaky)
        except CircuitOpenError:
            print(f"  attempt {attempt}: circuit OPEN -> failed fast (state={cb.state})")
        except RuntimeError:
            print(f"  attempt {attempt}: call failed (state={cb.state})")

    # 4) Job queue — submit, poll, get result.
    q = JobQueue()
    jid = q.submit(lambda: _ok(99))
    job = await q.join(jid)
    print(f"\nJob {jid}: status={job.status.value} result={job.result!r}")


def main(argv: Sequence[str] | None = None) -> int:
    _ = list(sys.argv[1:] if argv is None else argv)
    print("Production concerns demo (offline)\n" + "=" * 40)
    asyncio.run(_demo())
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
