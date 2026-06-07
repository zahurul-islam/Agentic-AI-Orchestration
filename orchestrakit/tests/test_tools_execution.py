# OrchestraKit — package regression tests: structured tool execution, timeouts, idempotency
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Coverage/regression tests for ``orchestrakit.tools.registry``.

Focus areas (per technical review):
- timeout *elapsed* behaviour — a slow tool must not block the caller past ``timeout_s``;
- idempotency keys — a retried side-effecting tool runs its body exactly once;
- structured execution + typed-error mapping for ``call_structured``;
- the legacy string ``call`` path for unknown tools and timeouts.
"""

from __future__ import annotations

import time

import pytest

from orchestrakit.tools import (
    IdempotencyStore,
    ToolRegistry,
    ToolResult,
    default_tools,
)
from orchestrakit.tools.base import Tool, ToolInputError, tool

# Generous upper bound: far below the body sleep (0.3s) but well above the timeout (0.02s),
# so the assertion proves the caller returned promptly without being flaky on a busy machine.
_ELAPSED_UPPER_BOUND_S = 0.15
_TIMEOUT_S = 0.02
_BODY_SLEEP_S = 0.3


def _slow_tool() -> Tool:
    @tool(name="slowpoke", description="Sleeps far longer than its timeout.", timeout_s=_TIMEOUT_S)
    def slowpoke(text: str) -> str:
        time.sleep(_BODY_SLEEP_S)
        return text

    return slowpoke


# --- timeout elapsed regression ----------------------------------------------------------------
def test_call_times_out_and_returns_observation_without_blocking_caller():
    reg = ToolRegistry([_slow_tool()])

    start = time.perf_counter()
    observation = reg.call("slowpoke", "hi")
    elapsed = time.perf_counter() - start

    assert isinstance(observation, str)
    assert "ToolTimeoutError" in observation
    # The key regression: the caller is protected, not blocked for the full body sleep.
    assert elapsed < _ELAPSED_UPPER_BOUND_S, f"caller blocked {elapsed:.3f}s — timeout not enforced"


def test_call_structured_times_out_with_typed_error_without_blocking_caller():
    reg = ToolRegistry([_slow_tool()])

    start = time.perf_counter()
    result = reg.call_structured("slowpoke", "hi")
    elapsed = time.perf_counter() - start

    assert isinstance(result, ToolResult)
    assert result.ok is False
    assert result.error_type == "ToolTimeoutError"
    assert elapsed < _ELAPSED_UPPER_BOUND_S, f"caller blocked {elapsed:.3f}s — timeout not enforced"


def test_no_timeout_set_runs_to_completion():
    @tool(name="fast", description="Runs instantly, no timeout configured.")
    def fast(text: str) -> str:
        return text.upper()

    reg = ToolRegistry([fast])
    assert reg.call("fast", "hi") == "HI"
    result = reg.call_structured("fast", "hi")
    assert result.ok is True and result.output == "HI"


# --- idempotency -------------------------------------------------------------------------------
def test_idempotency_key_caches_result_and_runs_body_once():
    calls = {"n": 0}

    @tool(name="charge", description="Charges a card (side effect).", side_effect="external")
    def charge(amount: str) -> str:
        calls["n"] += 1
        return f"charged:{amount}"

    reg = ToolRegistry([charge])

    first = reg.call_structured("charge", "10", idempotency_key="k1")
    second = reg.call_structured("charge", "10", idempotency_key="k1")

    assert first.ok is True and first.from_cache is False
    assert second.ok is True and second.from_cache is True
    assert second.output == first.output
    assert calls["n"] == 1, "side-effecting body must run exactly once for a repeated key"


def test_different_idempotency_keys_run_body_each_time():
    calls = {"n": 0}

    @tool(name="charge2", description="Charges a card.", side_effect="write")
    def charge(amount: str) -> str:
        calls["n"] += 1
        return f"charged:{amount}"

    reg = ToolRegistry([charge])
    reg.call_structured("charge2", "10", idempotency_key="a")
    reg.call_structured("charge2", "10", idempotency_key="b")
    assert calls["n"] == 2


def test_idempotency_does_not_cache_failures_so_retry_can_recover():
    # A transient failure must NOT be cached under the key: idempotency keys exist precisely so a
    # failed side-effecting call can be retried. Caching the failure would make it permanent.
    state = {"n": 0}

    @tool(name="flaky", description="Fails once, then succeeds.", side_effect="external")
    def flaky(amount: str) -> str:
        state["n"] += 1
        if state["n"] == 1:
            raise RuntimeError("transient")
        return f"charged:{amount}"

    reg = ToolRegistry([flaky])

    first = reg.call_structured("flaky", "10", idempotency_key="k1")
    assert first.ok is False and first.from_cache is False

    second = reg.call_structured("flaky", "10", idempotency_key="k1")
    assert second.ok is True, "retry under the same key must re-run, not replay a cached failure"
    assert second.from_cache is False
    assert state["n"] == 2

    # Once it succeeds, the success IS cached: a third call replays it without re-running.
    third = reg.call_structured("flaky", "10", idempotency_key="k1")
    assert third.ok is True and third.from_cache is True
    assert state["n"] == 2


def test_read_tools_ignore_idempotency_key():
    calls = {"n": 0}

    @tool(name="lookup", description="Reads a value (no side effect).", side_effect="read")
    def lookup(q: str) -> str:
        calls["n"] += 1
        return f"value:{q}"

    reg = ToolRegistry([lookup])
    first = reg.call_structured("lookup", "x", idempotency_key="k")
    second = reg.call_structured("lookup", "x", idempotency_key="k")
    # Re-reading is harmless and may be fresher; the key is ignored for read tools.
    assert first.from_cache is False and second.from_cache is False
    assert calls["n"] == 2


def test_idempotency_store_records_writes_and_is_queryable():
    @tool(name="writeit", description="Writes once.", side_effect="write")
    def writeit(text: str) -> str:
        return f"wrote:{text}"

    reg = ToolRegistry([writeit])
    reg.call_structured("writeit", "a", idempotency_key="k1")
    # Reach into the registry's own store (a freshly-created empty store is falsy, so an
    # injected empty store is replaced — we therefore observe the registry's instance).
    store = reg._idempotency
    assert len(store) == 1
    assert store.get("writeit", "k1") is not None
    assert store.get("writeit", "missing") is None


def test_idempotency_store_can_be_injected_when_prepopulated():
    store = IdempotencyStore()
    store.put("seed", "s", ToolResult(ok=True, output="seeded"))

    @tool(name="writeit2", description="Writes once.", side_effect="write")
    def writeit(text: str) -> str:
        return f"wrote:{text}"

    reg = ToolRegistry([writeit], idempotency_store=store)
    # A non-empty store is truthy, so the registry keeps the injected instance.
    assert reg._idempotency is store
    reg.call_structured("writeit2", "a", idempotency_key="k1")
    assert store.get("writeit2", "k1") is not None


# --- structured execution / typed errors -------------------------------------------------------
def test_call_structured_success_path():
    @tool(name="echo", description="Echoes input back.")
    def echo(text: str) -> str:
        return text

    reg = ToolRegistry([echo])
    result = reg.call_structured("echo", "hello")
    assert result == ToolResult(ok=True, output="hello")
    assert result.as_observation() == "hello"


def test_call_structured_maps_tool_input_error_to_typed_failure():
    @tool(name="validate", description="Rejects bad input.")
    def validate(text: str) -> str:
        raise ToolInputError("input failed schema validation")

    reg = ToolRegistry([validate])
    result = reg.call_structured("validate", "bad")
    assert result.ok is False
    assert result.error_type == "ToolInputError"
    assert "schema validation" in result.error_message
    assert result.as_observation().startswith("Error: ToolInputError:")


def test_call_structured_wraps_unexpected_exception_as_execution_error():
    @tool(name="boom", description="Raises a plain exception.")
    def boom(text: str) -> str:
        raise ValueError("kaboom")

    reg = ToolRegistry([boom])
    result = reg.call_structured("boom", "x")
    assert result.ok is False
    # A non-ToolError is wrapped so callers see a consistent execution-error type.
    assert result.error_type == "ToolExecutionError"
    assert "kaboom" in result.error_message


def test_call_structured_unknown_tool_returns_typed_error():
    reg = ToolRegistry([])
    result = reg.call_structured("nope", "x")
    assert result.ok is False
    assert result.error_type == "ToolError"
    assert "unknown tool" in result.error_message


def test_call_unknown_tool_returns_error_observation_string():
    reg = ToolRegistry(default_tools())
    observation = reg.call("does_not_exist", "x")
    assert isinstance(observation, str)
    assert "unknown tool" in observation
    # Lists the available tools so the agent can recover.
    assert "calculator" in observation


# --- registry surface smoke --------------------------------------------------------------------
def test_register_rejects_duplicate_names():
    @tool(name="dup", description="A tool.")
    def dup(text: str) -> str:
        return text

    reg = ToolRegistry([dup])
    with pytest.raises(ValueError):
        reg.register(dup)


def test_render_specs_and_iteration_smoke():
    reg = ToolRegistry(default_tools())
    specs = reg.render_specs()
    assert "calculator" in specs and "word_count" in specs
    assert len(reg) == len(reg.names()) == len(list(reg))

    empty = ToolRegistry([])
    assert empty.render_specs() == "(no tools available)"
