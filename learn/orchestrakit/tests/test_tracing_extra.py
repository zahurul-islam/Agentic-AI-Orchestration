# OrchestraKit — package unit tests: tracing spans (Chapter 14)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Covers the in-process tracer: span recording, nesting, durations, errors, and export."""

from __future__ import annotations

import time

import pytest

from orchestrakit.obs.tracing import Span, Tracer


def test_a_span_records_its_name_and_a_positive_duration():
    tracer = Tracer()
    with tracer.span("research", topic="fusion"):
        time.sleep(0.001)
    spans = tracer.spans()
    assert len(spans) == 1
    span = spans[0]
    assert isinstance(span, Span)
    assert span.name == "research"
    assert span.attributes == {"topic": "fusion"}
    assert span.duration_ms > 0.0
    assert span.end >= span.start


def test_nested_spans_record_parent_child_relationship():
    tracer = Tracer()
    with tracer.span("outer"), tracer.span("inner"):
        pass
    by_name = {s.name: s for s in tracer.spans()}
    assert by_name.keys() == {"outer", "inner"}
    # inner is recorded with outer as its parent; outer is a root span.
    assert by_name["inner"].parent_id == by_name["outer"].span_id
    assert by_name["outer"].parent_id is None
    # span ids are unique.
    ids = [s.span_id for s in tracer.spans()]
    assert len(set(ids)) == len(ids)


def test_sibling_spans_share_no_parent_when_at_top_level():
    tracer = Tracer()
    with tracer.span("a"):
        pass
    with tracer.span("b"):
        pass
    parents = {s.name: s.parent_id for s in tracer.spans()}
    assert parents == {"a": None, "b": None}


def test_an_exception_inside_a_span_still_records_the_span():
    tracer = Tracer()
    with pytest.raises(ValueError), tracer.span("boom", attempt=1):
        raise ValueError("kaboom")
    # the finally block records the span even though the body raised.
    spans = tracer.spans()
    assert len(spans) == 1
    assert spans[0].name == "boom"
    assert spans[0].attributes == {"attempt": 1}
    # the stack is unwound, so the next span is a clean root.
    with tracer.span("after"):
        pass
    assert tracer.spans()[-1].parent_id is None


def test_exception_unwinds_nested_stack_correctly():
    tracer = Tracer()
    with pytest.raises(RuntimeError), tracer.span("parent"), tracer.span("child"):
        raise RuntimeError("fail")
    by_name = {s.name: s for s in tracer.spans()}
    # both spans recorded; child still nested under parent.
    assert by_name["child"].parent_id == by_name["parent"].span_id
    assert by_name["parent"].parent_id is None


def test_spans_returns_a_copy_and_reset_clears_state():
    tracer = Tracer()
    with tracer.span("x"):
        pass
    snapshot = tracer.spans()
    snapshot.clear()  # mutating the returned list must not affect the tracer
    assert len(tracer.spans()) == 1
    tracer.reset()
    assert tracer.spans() == []


def test_to_list_is_json_friendly():
    tracer = Tracer()
    with tracer.span("plan", phase="start"):
        pass
    rows = tracer.to_list()
    assert len(rows) == 1
    row = rows[0]
    assert row["name"] == "plan"
    assert row["attributes"] == {"phase": "start"}
    assert row["parent_id"] is None
    assert isinstance(row["duration_ms"], float)
    assert row["trace_id"] == tracer.trace_id
    assert set(row) == {"name", "span_id", "parent_id", "trace_id", "duration_ms", "attributes"}
