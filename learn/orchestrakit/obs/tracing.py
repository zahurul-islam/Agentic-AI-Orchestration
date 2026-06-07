# OrchestraKit · Chapter 14 — Production Foundations
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Tracing — see what a multi-agent run actually did, and how long each part took.

In production, "the agent was slow / wrong" is undebuggable without a trace: a tree of timed
**spans** (plan, each research worker, synthesize) with attributes. This is a minimal, in-process
tracer that records exactly that. It mirrors OpenTelemetry's mental model (spans, parent/child,
attributes, duration) so the concepts transfer. `obs/otel.py` ships a thin bridge that maps these
spans onto the real OpenTelemetry SDK + an OTLP exporter when the optional `[otel]` extra is
installed (`pip install -e '.[otel]'`); without it the bridge degrades to a no-op so there is no
hard dependency.

Usage:
    with tracer.span("research", topic=topic):
        with tracer.span("synthesize"):
            ...
    tracer.spans()   # the recorded tree, with durations
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Span:
    name: str
    span_id: str
    parent_id: str | None
    start: float
    end: float
    trace_id: str
    attributes: dict[str, Any] = field(default_factory=dict)

    @property
    def duration_ms(self) -> float:
        return (self.end - self.start) * 1000.0


class Tracer:
    """Records spans in memory. Thread-unsafe by design (one tracer per request/worker is fine).

    Every span this tracer emits shares one ``trace_id`` (the W3C trace-id). Spans sharing a
    ``trace_id`` form one tree — which is what makes cross-process reassembly possible. Create a
    fresh ``Tracer`` per request so concurrent requests don't interleave spans or corrupt the
    parent/child stack.
    """

    def __init__(self, trace_id: str | None = None) -> None:
        self.trace_id = trace_id or uuid.uuid4().hex
        self._spans: list[Span] = []
        self._stack: list[str] = []

    @contextmanager
    def span(self, name: str, **attributes: Any) -> Iterator[None]:
        span_id = uuid.uuid4().hex[:12]
        parent_id = self._stack[-1] if self._stack else None
        self._stack.append(span_id)
        start = time.perf_counter()
        try:
            yield
        finally:
            end = time.perf_counter()
            self._stack.pop()
            self._spans.append(
                Span(name, span_id, parent_id, start, end, self.trace_id, dict(attributes))
            )

    def spans(self) -> list[Span]:
        return list(self._spans)

    def reset(self) -> None:
        self._spans.clear()
        self._stack.clear()

    def to_list(self) -> list[dict]:
        """JSON-friendly recent spans (for /api/traces and dashboards)."""
        return [
            {
                "name": s.name,
                "span_id": s.span_id,
                "parent_id": s.parent_id,
                "trace_id": s.trace_id,
                "duration_ms": round(s.duration_ms, 3),
                "attributes": s.attributes,
            }
            for s in self._spans
        ]


# A process-global tracer is convenient for one-off demos and single-request scripts. In a real
# service, create a tracer per request (see `apps/research-report/server/app.py`) so concurrent
# requests don't interleave spans and every span carries that request's own `trace_id`.
tracer = Tracer()
