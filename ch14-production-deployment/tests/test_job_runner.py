# OrchestraKit · Chapter 14 — Production Deployment
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 14 — the async job lifecycle + a circuit breaker for resilience."""

from __future__ import annotations

import pytest
from job_runner import run_job, run_resilient

from orchestrakit.runtime.jobs import JobStatus
from orchestrakit.runtime.recovery import CircuitBreaker, CircuitOpenError


# --- the job lifecycle ----------------------------------------------------------------------
async def test_job_runs_to_completion_with_a_result():
    async def work() -> str:
        return "report-42"

    job = await run_job(work)
    assert job.status == JobStatus.DONE
    assert job.result == "report-42"


async def test_a_failing_job_is_captured_not_raised():
    async def work() -> str:
        raise RuntimeError("boom")

    job = await run_job(work)          # must NOT raise — the queue records the failure
    assert job.status == JobStatus.FAILED
    assert "boom" in (job.error or "")


# --- resilience: the circuit breaker --------------------------------------------------------
async def _ok():
    return "ok"


async def _failing():
    raise RuntimeError("dependency down")


async def test_success_keeps_the_breaker_closed():
    breaker = CircuitBreaker(fail_max=3)
    job = await run_resilient(_ok, breaker)
    assert job.status == JobStatus.DONE
    assert breaker.state == "closed"


async def test_consecutive_failures_open_the_breaker():
    breaker = CircuitBreaker(fail_max=3)
    for _ in range(3):
        job = await run_resilient(_failing, breaker)   # each returns a FAILED job, does not raise
        assert job.status == JobStatus.FAILED
    assert breaker.state == "open"                      # tripped after fail_max failures


async def test_open_breaker_fast_fails_without_running_the_work():
    breaker = CircuitBreaker(fail_max=2)
    for _ in range(2):
        await run_resilient(_failing, breaker)
    assert breaker.state == "open"

    ran = {"called": False}

    async def work():
        ran["called"] = True
        return "should not run"

    with pytest.raises(CircuitOpenError):
        await run_resilient(work, breaker)
    assert ran["called"] is False                       # the work was skipped — the point of the breaker


async def test_breaker_half_opens_after_cooldown():
    clock = {"t": 0.0}
    breaker = CircuitBreaker(fail_max=1, cooldown=30.0, now=lambda: clock["t"])
    await run_resilient(_failing, breaker)
    assert breaker.state == "open"
    clock["t"] = 31.0                                   # advance past the cooldown
    assert breaker.state == "half_open"                 # a trial call is allowed again


def test_half_open_admits_exactly_one_probe():
    """Definition 14.2: half-open admits a *single* probe; concurrent probes must be rejected."""
    clock = {"t": 0.0}
    breaker = CircuitBreaker(fail_max=1, cooldown=30.0, now=lambda: clock["t"])
    with pytest.raises(RuntimeError):
        breaker.call(lambda: (_ for _ in ()).throw(RuntimeError("down")))  # trip it open
    assert breaker.state == "open"
    clock["t"] = 31.0
    assert breaker.state == "half_open"

    started = {"first": False}

    def slow_probe() -> str:
        started["first"] = True
        # While this probe is "in flight", a concurrent call must be rejected.
        with pytest.raises(CircuitOpenError):
            breaker.call(lambda: "second probe should not run")
        return "ok"

    assert breaker.call(slow_probe) == "ok"             # the single probe succeeds → closes
    assert started["first"] is True
    assert breaker.state == "closed"


def test_traces_are_isolated_by_trace_id():
    """Each Tracer carries its own trace_id; concurrent requests don't share a span list."""
    from orchestrakit.obs.tracing import Tracer

    t1, t2 = Tracer(), Tracer()
    assert t1.trace_id != t2.trace_id
    with t1.span("a"):
        with t2.span("x"):          # interleaved like concurrent requests
            pass
    # Each tracer only holds its own spans, all stamped with its own trace_id.
    assert [s.name for s in t1.spans()] == ["a"]
    assert [s.name for s in t2.spans()] == ["x"]
    assert all(s.trace_id == t1.trace_id for s in t1.spans())
    assert all(s.trace_id == t2.trace_id for s in t2.spans())
