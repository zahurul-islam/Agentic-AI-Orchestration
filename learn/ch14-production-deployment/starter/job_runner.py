# OrchestraKit · Chapter 14 — Production Deployment  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Run agent work as an async **job**, with a **circuit breaker** for resilience — your turn.

Long agent runs are submitted as jobs (queued → running → done/failed). In production those jobs
call flaky dependencies, so you guard them with a circuit breaker: after a few consecutive failures
it *opens* and fast-fails further calls without running them, then *half-opens* after a cooldown.

WHAT IS ALREADY DONE FOR YOU:
  • `JobQueue` / `Job` / `JobStatus` (the lifecycle) and `CircuitBreaker` / `CircuitOpenError`.

WHAT YOU IMPLEMENT (TODO 1–2):
  1. `run_job(work)`              — submit `work` to a fresh `JobQueue`, run to completion, return the Job.
  2. `run_resilient(work, breaker)` — fast-fail while the breaker is open; else run the job and report
                                      its outcome to the breaker.

    cd learn/ch14-production-deployment && ./setup.sh && source .venv/bin/activate
    pytest tests        # red until the two TODOs are done
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

# --- make the shared OrchestraKit package importable when run directly (no install needed) ---
import sys as _sys
from pathlib import Path as _Path
_ork_root = next((p for p in _Path(__file__).resolve().parents if (p / "orchestrakit").is_dir()), None)
if _ork_root and str(_ork_root) not in _sys.path:
    _sys.path.insert(0, str(_ork_root))
# ----------------------------------------------------------------------------------------------

from orchestrakit.runtime.jobs import Job, JobQueue, JobStatus
from orchestrakit.runtime.recovery import CircuitBreaker, CircuitOpenError


async def run_job(work: Callable[[], Awaitable[Any]]) -> Job:
    """TODO 1 — submit ``work`` to a fresh ``JobQueue`` and run it to completion.

      • ``queue = JobQueue()``;  ``return await queue.run(work)``
      • A failing job must be CAPTURED (status FAILED + error), not raised — `queue.run` does that.
    """
    raise NotImplementedError("TODO 1 — run the job on a JobQueue and return it")


async def run_resilient(work: Callable[[], Awaitable[Any]], breaker: CircuitBreaker) -> Job:
    """TODO 2 — run a job guarded by the circuit breaker.

    Steps:
      • If ``breaker.state == "open"``: raise ``CircuitOpenError(...)`` WITHOUT running the work
        (fast-fail — the whole point is to stop hammering a failing dependency).
      • Otherwise ``job = await run_job(work)``.
      • Report the outcome to the breaker so it can count failures / reset on success. Define a sync
        ``_outcome()`` that raises ``RuntimeError(job.error)`` if ``job.status == JobStatus.FAILED``
        else returns ``job.result``, and call ``breaker.call(_outcome)`` inside a try/except that
        re-raises ``CircuitOpenError`` but swallows the job's own failure (the Job already carries it).
      • Return the Job.
    """
    raise NotImplementedError("TODO 2 — fast-fail when open, else run and report to the breaker")


def main() -> None:  # pragma: no cover
    import asyncio

    breaker = CircuitBreaker(fail_max=3)

    async def sample_work() -> str:
        await asyncio.sleep(0)
        return "report ready"

    job = asyncio.run(run_resilient(sample_work, breaker))
    print(f"status={job.status.value}  result={job.result!r}  breaker={breaker.state}")


if __name__ == "__main__":
    main()
