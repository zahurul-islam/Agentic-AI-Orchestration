# OrchestraKit · Chapter 15 — Security & Governance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Rate limiting — cap how often an actor/tool may act within a window.

A governed agent that can call a tool in a loop can still do damage at volume (cost, spam, DoS). The
`RateLimiter` adds a deterministic fixed-window cap: at most `limit` calls per `window` seconds for
each `key` (e.g. "actor:tool"). When the cap is exceeded, the caller gets a clear deny reason.

The clock is injected (`now`), so behaviour is fully deterministic in tests — no wall-clock sleeps.
"""

from __future__ import annotations

import time
from collections.abc import Callable


class RateLimiter:
    """Deterministic fixed-window rate limiter.

    Each `key` may be allowed at most `limit` times within any `window`-second window. The first call
    in a window starts the window; once the count reaches `limit`, further calls are denied until the
    window rolls over."""

    def __init__(
        self, *, limit: int, window: float = 60.0, now: Callable[[], float] = time.time
    ) -> None:
        if limit < 1:
            raise ValueError("limit must be >= 1")
        if window <= 0:
            raise ValueError("window must be > 0")
        self.limit = limit
        self.window = window
        self._now = now
        self._windows: dict[str, tuple[float, int]] = {}  # key -> (window_start, count)

    def allow(self, key: str) -> bool:
        """Return True if `key` is under its cap (and count this call), False if it has hit the cap."""
        now = self._now()
        start, count = self._windows.get(key, (now, 0))
        if now - start >= self.window:
            start, count = now, 0  # window rolled over
        if count >= self.limit:
            self._windows[key] = (start, count)
            return False
        self._windows[key] = (start, count + 1)
        return True

    def remaining(self, key: str) -> int:
        """How many calls `key` has left in the current window (0 if at/over the cap)."""
        now = self._now()
        start, count = self._windows.get(key, (now, 0))
        if now - start >= self.window:
            return self.limit
        return max(0, self.limit - count)
