# OrchestraKit — package unit tests: core (Message, LLM client, providers)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Direct unit tests for the framework's core layer, independent of any chapter exercise."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest

from orchestrakit.core.llm import (
    LLMClient,
    LLMProvider,
    LLMResponse,
    LLMTransientError,
    Usage,
    estimate_cost,
)
from orchestrakit.core.message import Message, Role
from orchestrakit.core.providers.scripted import ScriptedProvider


# --- Message --------------------------------------------------------------------------------
def test_message_constructors_set_roles():
    assert Message.user("hi").role is Role.USER
    assert Message.system("s").role is Role.SYSTEM
    assert Message.assistant("a").role is Role.ASSISTANT
    assert Message.tool("t").role is Role.TOOL


def test_message_is_immutable():
    m = Message.user("hi")
    with pytest.raises(
        AttributeError
    ):  # frozen dataclass raises FrozenInstanceError (an AttributeError)
        m.content = "changed"  # type: ignore[misc]


def test_message_replace_returns_a_new_object():
    m = Message.user("hi")
    m2 = m.replace(content="bye")
    assert m2.content == "bye" and m.content == "hi" and m2 is not m


def test_with_metadata_merges_without_mutation():
    m = Message.user("hi").with_metadata(a=1)
    m2 = m.with_metadata(b=2)
    assert m.metadata == {"a": 1} and m2.metadata == {"a": 1, "b": 2}


# --- Usage / cost ---------------------------------------------------------------------------
def test_usage_addition_and_subtraction():
    a = Usage(prompt_tokens=10, completion_tokens=5)
    b = Usage(prompt_tokens=3, completion_tokens=2)
    assert (a + b).total_tokens == 20
    assert (a - b) == Usage(prompt_tokens=7, completion_tokens=3)


def test_estimate_cost_uses_the_price_table_and_defaults_to_zero():
    assert estimate_cost("echo", Usage(1000, 1000)) == 0.0
    cost = estimate_cost("gpt-4o-mini", Usage(1000, 1000))
    assert cost == pytest.approx(0.00015 + 0.0006)
    assert estimate_cost("unknown-model", Usage(1000, 1000)) == 0.0  # unknown → free, never crashes


# --- LLMClient: retries, accounting, streaming ----------------------------------------------
class _FlakyProvider(LLMProvider):
    name = "flaky"

    def __init__(self, fail_times: int) -> None:
        self.fail_times = fail_times
        self.attempts = 0

    def complete(self, messages: Sequence[Message], *, model: str, **options: Any) -> LLMResponse:
        self.attempts += 1
        if self.attempts <= self.fail_times:
            raise LLMTransientError("503")
        return LLMResponse(content="ok", model=model, usage=Usage(2, 3))


def _client(provider: LLMProvider, **kw: Any) -> LLMClient:
    return LLMClient(provider, model="scripted", backoff_base=0.0, sleep=lambda _s: None, **kw)


def test_client_retries_transient_then_succeeds():
    p = _FlakyProvider(fail_times=2)
    resp = _client(p, retries=2).complete([Message.user("q")])
    assert resp.content == "ok"
    assert p.attempts == 3  # 2 failures + 1 success


def test_client_gives_up_after_the_retry_budget():
    p = _FlakyProvider(fail_times=5)
    with pytest.raises(LLMTransientError):
        _client(p, retries=2).complete([Message.user("q")])
    assert p.attempts == 3  # initial + 2 retries, then re-raises


def test_client_records_usage_and_cost_only_on_success():
    client = _client(_FlakyProvider(fail_times=1), retries=2)
    client.complete([Message.user("q")])
    assert client.call_count == 1  # one accounted call despite the retry
    assert client.total_usage.total_tokens == 5


def test_client_reset_accounting():
    client = LLMClient(ScriptedProvider(["a", "b"]), model="scripted")
    client.complete([Message.user("q")])
    client.reset_accounting()
    assert client.call_count == 0 and client.total_usage.total_tokens == 0


def test_streaming_yields_delta_then_done_with_usage():
    client = LLMClient(ScriptedProvider(["hello"]), model="scripted")
    chunks = list(client.stream([Message.user("q")]))
    assert chunks[0].delta == "hello"
    assert chunks[-1].done and chunks[-1].usage is not None


def test_scripted_provider_exhaustion_raises():
    from orchestrakit.core.llm import LLMError

    client = LLMClient(ScriptedProvider(["only-one"]), model="scripted")
    client.complete([Message.user("q")])
    with pytest.raises(LLMError):  # ScriptedProvider raises LLMError when the script runs out
        client.complete([Message.user("q")])
