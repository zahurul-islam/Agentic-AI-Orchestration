# OrchestraKit · Chapter 14 — Production Foundations
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Failure recovery — keep a 100-agent run alive when individual agents fail.

Chapter 6 flagged it: `asyncio.gather` without `return_exceptions=True` lets one failed worker sink
the whole batch. At small scale that's fine; at scale it's fatal — with 100 workers, *something*
will fail every run, and "all or nothing" means "nothing." Two tools fix this:

  resilient_gather  — run everything, return the successes AND the failures separately, so you can
                      synthesize from the 97 that worked and report the 3 that didn't.
  CircuitBreaker    — stop hammering a dependency that's already failing (a down provider, a rate
                      limit): after N consecutive failures the breaker "opens" and fails fast until
                      a cooldown elapses, giving the dependency time to recover.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar, cast

T = TypeVar("T")


async def resilient_gather(coros: list[Awaitable[T]]) -> tuple[list[T], list[Exception]]:
    """Run all coroutines; return (successful results, exceptions). One failure never sinks the batch."""
    settled = await asyncio.gather(*coros, return_exceptions=True)
    results: list[T] = []
    errors: list[Exception] = []
    for item in settled:
        if isinstance(item, Exception):
            errors.append(item)
        else:
            results.append(cast("T", item))
    return results, errors


class CircuitOpenError(RuntimeError):
    """Raised when a call is attempted while the breaker is open."""


class CircuitBreaker:
    """A simple circuit breaker: open after `fail_max` consecutive failures; recover after `cooldown`.

    `now` is injectable so behavior is deterministic in tests (no real clock dependency).
    """

    def __init__(
        self, *, fail_max: int = 3, cooldown: float = 30.0, now: Callable[[], float] | None = None
    ) -> None:
        import time

        self.fail_max = fail_max
        self.cooldown = cooldown
        self._now = now or time.monotonic
        self._failures = 0
        self._opened_at: float | None = None
        # True while a single half-open probe is running. Definition 14.2 admits *one* probe;
        # a purely time-derived state would admit every concurrent caller and re-flood the
        # recovering dependency, so the single-probe guarantee needs a flag, not just a clock.
        self._half_open_in_flight = False

    @property
    def state(self) -> str:
        if self._opened_at is None:
            return "closed"
        if self._now() - self._opened_at >= self.cooldown:
            return "half_open"  # cooldown elapsed — allow one trial call
        return "open"

    def call(self, fn: Callable[[], T]) -> T:
        """Run `fn` through the breaker. Fails fast (CircuitOpenError) while open.

        In ``half_open`` exactly one probe is admitted: the first caller sets
        ``_half_open_in_flight`` and runs ``fn``; concurrent callers are rejected with
        ``CircuitOpenError`` until the probe settles (success closes the breaker, failure
        re-opens it).
        """
        state = self.state
        if state == "open":
            raise CircuitOpenError(f"circuit open ({self._failures} consecutive failures)")
        if state == "half_open":
            if self._half_open_in_flight:
                raise CircuitOpenError("circuit half-open — a probe is already in flight")
            self._half_open_in_flight = True
        try:
            result = fn()
        except Exception:
            self._failures += 1
            # Open after fail_max consecutive failures, or immediately if a half-open probe
            # fails (the dependency is still unhealthy — restart the cooldown).
            if state == "half_open" or self._failures >= self.fail_max:
                self._opened_at = self._now()
            self._half_open_in_flight = False
            raise
        # success: reset
        self._failures = 0
        self._opened_at = None
        self._half_open_in_flight = False
        return result
