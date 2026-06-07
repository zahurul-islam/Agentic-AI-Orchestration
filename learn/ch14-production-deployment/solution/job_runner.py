# OrchestraKit · Chapter 14 — Production Deployment  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Production patterns: async **jobs** plus a **circuit breaker** for resilience.

Long agent runs don't fit a synchronous request — you submit work, get an id, and poll. But in
production the work calls flaky dependencies (a model API, a database), and hammering a failing
dependency makes the outage worse. A **circuit breaker** fixes that: after a few consecutive
failures it "opens" and fast-fails further calls without running them, giving the dependency time to
recover, then "half-opens" after a cooldown to test the water.

You combine OrchestraKit's ``JobQueue`` (lifecycle: queued → running → done/failed) with its
``CircuitBreaker`` so a run is fast-failed while the breaker is open — the resilience pattern every
production agent service needs.

    python solution/job_runner.py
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


# region run
async def run_job(work: Callable[[], Awaitable[Any]]) -> Job:
    """Submit ``work`` to a fresh job queue, run it to completion, and return the finished Job.

    A failing job is captured (status FAILED + error), not raised — the lifecycle a production
    queue must expose to its pollers.
    """
    queue = JobQueue()
    return await queue.run(work)
# endregion


# region resilient
async def run_resilient(work: Callable[[], Awaitable[Any]], breaker: CircuitBreaker) -> Job:
    """Run a job guarded by a circuit breaker.

    While the breaker is **open**, fast-fail with ``CircuitOpenError`` *without running the work* —
    that is the whole point, to stop hammering a failing dependency. Otherwise run the job and report
    its outcome to the breaker (a job failure counts toward opening it; a success resets it). The
    finished Job is returned; only an open circuit raises.
    """
    if breaker.state == "open":
        raise CircuitOpenError("circuit open — refusing to run while the dependency is unhealthy")

    job = await run_job(work)

    def _outcome() -> Any:
        if job.status == JobStatus.FAILED:
            raise RuntimeError(job.error or "job failed")
        return job.result

    try:
        breaker.call(_outcome)          # records success (reset) or failure (count → maybe open)
    except CircuitOpenError:
        raise
    except Exception:
        pass                            # the failure is recorded on the breaker; the Job carries it
    return job
# endregion


def main() -> None:  # pragma: no cover
    import asyncio

    breaker = CircuitBreaker(fail_max=3)

    async def sample_work() -> str:
        await asyncio.sleep(0)          # stand-in for a long agent run
        return "report ready"

    job = asyncio.run(run_resilient(sample_work, breaker))
    print(f"status={job.status.value}  result={job.result!r}  breaker={breaker.state}")


if __name__ == "__main__":
    main()
