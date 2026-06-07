# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 2 — reliable structured output from an unreliable model.

Deterministic and offline: `ScriptedProvider` plays a fixed script of completions, so we can assert
the exact behaviour of the parse + repair loop, and a tiny `FlakyProvider` proves the client's
transient-retry path.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest
from llm_assistant import MalformedReply, ResearchAssistant, Reply, ask, parse_reply

from orchestrakit.core.llm import LLMClient, LLMProvider, LLMResponse, LLMTransientError, Usage
from orchestrakit.core.message import Message
from orchestrakit.core.providers.scripted import ScriptedProvider


def _client(script: Sequence[str]) -> LLMClient:
    return LLMClient(ScriptedProvider(list(script)), model="scripted")


# --- parsing + validation -------------------------------------------------------------------
def test_parse_reply_extracts_answer_and_confidence():
    reply = parse_reply("ANSWER: an agent acts in a loop.\nCONFIDENCE: 0.8")
    assert reply == Reply(answer="an agent acts in a loop.", confidence=0.8)


def test_parse_reply_rejects_missing_confidence():
    with pytest.raises(MalformedReply):
        parse_reply("ANSWER: no confidence here")


def test_parse_reply_rejects_out_of_range_confidence():
    with pytest.raises(MalformedReply):
        parse_reply("ANSWER: too sure\nCONFIDENCE: 1.7")


# --- the happy path -------------------------------------------------------------------------
def test_well_formed_reply_first_try():
    turn = ask("what is an agent?",
               client=_client(["ANSWER: An agent acts in a loop.\nCONFIDENCE: 0.9"]))
    assert turn.ok and turn.attempts == 1
    assert turn.reply.answer == "An agent acts in a loop."
    assert turn.reply.confidence == 0.9
    assert turn.total_tokens > 0          # the client accounted tokens


# --- the repair loop ------------------------------------------------------------------------
def test_malformed_reply_is_repaired_on_the_second_call():
    client = _client(["I forgot the format entirely.",
                      "ANSWER: Fixed it.\nCONFIDENCE: 0.7"])
    turn = ResearchAssistant(client, max_repairs=1).ask("q")
    assert turn.ok and turn.attempts == 2
    assert turn.reply.answer == "Fixed it."
    assert client.call_count == 2         # exactly one repair follow-up


def test_repairs_exhausted_returns_not_ok_fallback():
    client = _client(["still bad", "also bad"])
    turn = ResearchAssistant(client, max_repairs=1).ask("q")
    assert not turn.ok
    assert turn.attempts == 2
    assert turn.reply.confidence == 0.0   # fallback flags low trust


# --- resilience: transient failures are retried by the client -------------------------------
class _FlakyProvider(LLMProvider):
    """Raises a transient error `fail_times` times, then returns a well-formed reply."""

    name = "flaky"

    def __init__(self, fail_times: int) -> None:
        self.fail_times = fail_times
        self.attempts = 0

    def complete(self, messages: Sequence[Message], *, model: str, **options: Any) -> LLMResponse:
        self.attempts += 1
        if self.attempts <= self.fail_times:
            raise LLMTransientError("temporary 503")
        return LLMResponse(content="ANSWER: Recovered.\nCONFIDENCE: 0.6", model=model,
                           usage=Usage(prompt_tokens=5, completion_tokens=5))


def test_transient_failure_is_retried_then_succeeds():
    provider = _FlakyProvider(fail_times=1)
    client = LLMClient(provider, model="scripted", backoff_base=0.0, sleep=lambda _s: None)
    turn = ResearchAssistant(client).ask("q")
    assert turn.ok and turn.reply.answer == "Recovered."
    assert provider.attempts == 2         # one failure + one success
    assert client.call_count == 1         # usage recorded once, only for the successful call
