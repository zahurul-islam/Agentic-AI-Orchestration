# OrchestraKit · Chapter 14 — Production Foundations
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""OpenTelemetry bridge — export in-house :class:`~orchestrakit.obs.tracing.Span`s via the OTel SDK.

The in-house tracer (``obs/tracing.py``) mirrors OpenTelemetry's model (spans, parent/child,
attributes, duration, ``trace_id``) on purpose, so porting to the real SDK is mechanical. This
module does that port. It is **guarded**: the OpenTelemetry SDK is an *optional* dependency
(``pip install -e '.[otel]'``). If it is not installed, :data:`OTEL_AVAILABLE` is ``False`` and
:func:`export_spans` becomes a no-op — there is no hard dependency on OTel.

    from orchestrakit.obs.tracing import Tracer
    from orchestrakit.obs.otel import export_spans

    tracer = Tracer()
    with tracer.span("research", topic="climate"):
        ...
    export_spans(tracer)   # ships the recorded spans to the configured OTLP endpoint (or no-ops)

Attribute naming: where it applies, prefer the OpenTelemetry GenAI semantic conventions
(``gen_ai.system``, ``gen_ai.request.model``, ``gen_ai.usage.input_tokens`` /
``gen_ai.usage.output_tokens``, ``gen_ai.operation.name``) so spans are interoperable with
Phoenix / Langfuse / Grafana out of the box.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from orchestrakit.obs.tracing import Tracer

try:  # optional dependency — declared as the `[otel]` extra in pyproject.toml
    from opentelemetry import trace as _otel_trace
    from opentelemetry.sdk.trace import TracerProvider as _TracerProvider

    OTEL_AVAILABLE = True
except Exception:  # pragma: no cover - exercised only when the extra is absent
    _otel_trace = None
    _TracerProvider = None
    OTEL_AVAILABLE = False


def export_spans(tracer: Tracer, *, service_name: str = "orchestrakit") -> int:
    """Replay ``tracer``'s recorded spans into the global OTel SDK tracer.

    Returns the number of spans exported (0 when the OTel SDK is not installed, so callers can
    branch on it). The in-house ``trace_id`` is carried into each OTel span's attributes so the
    two systems' trees can be correlated.
    """
    if not OTEL_AVAILABLE:  # no-op without the [otel] extra — keeps OTel a soft dependency
        return 0

    provider = _otel_trace.get_tracer_provider()
    if not isinstance(provider, _TracerProvider):  # pragma: no cover - depends on app setup
        _otel_trace.set_tracer_provider(_TracerProvider())
    otel_tracer = _otel_trace.get_tracer(service_name)

    spans = tracer.spans()
    for span in spans:
        with otel_tracer.start_as_current_span(span.name) as otel_span:
            otel_span.set_attribute("orchestrakit.trace_id", span.trace_id)
            otel_span.set_attribute("orchestrakit.span_id", span.span_id)
            if span.parent_id is not None:
                otel_span.set_attribute("orchestrakit.parent_id", span.parent_id)
            otel_span.set_attribute("duration_ms", span.duration_ms)
            for key, value in span.attributes.items():
                otel_span.set_attribute(key, value)
    return len(spans)
