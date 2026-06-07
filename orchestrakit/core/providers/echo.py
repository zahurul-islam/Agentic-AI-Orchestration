# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""EchoProvider — an offline, deterministic LLM backend.

It needs no network and no API key, so the whole framework stays runnable and testable from
Chapter 2 onward. Its "completion" is a canned transformation of the last user message, and it
reports realistic token usage via the estimator in `tokens.py`. It also implements *native*
streaming (word by word) so we can exercise the streaming code path without a real provider.

You will reach for EchoProvider constantly: in unit tests, in CI, and whenever you want to run
the multi-agent machinery without paying for or waiting on a real model.
"""

from __future__ import annotations

import time
from collections.abc import Iterator, Sequence
from typing import Any

from orchestrakit.core.llm import (
    LLMProvider,
    LLMResponse,
    LLMTransientError,
    StreamChunk,
    Usage,
)
from orchestrakit.core.message import Message, Role
from orchestrakit.core.tokens import count_message_tokens, count_tokens


class EchoProvider(LLMProvider):
    """Deterministic offline provider.

    Parameters
    ----------
    prefix:
        Text prepended to the echoed content, so tests can tell completions apart.
    fail_times:
        If > 0, raise `LLMTransientError` this many times before succeeding. Lets tests exercise
        the client's retry/backoff logic deterministically.
    stream_delay:
        Optional sleep between streamed words (seconds). Defaults to 0 so tests are instant.
    """

    name = "echo"

    def __init__(
        self,
        prefix: str = "echo:",
        fail_times: int = 0,
        stream_delay: float = 0.0,
        latency: float = 0.0,
    ) -> None:
        self.prefix = prefix
        self._remaining_failures = fail_times
        self.stream_delay = stream_delay
        self.latency = latency  # simulated per-call latency (seconds) for parallelism demos

    # --- internal --------------------------------------------------------------------------
    def _maybe_fail(self) -> None:
        if self._remaining_failures > 0:
            self._remaining_failures -= 1
            raise LLMTransientError("simulated transient failure")

    def _reply_text(self, messages: Sequence[Message]) -> str:
        last_user = next((m for m in reversed(messages) if m.role is Role.USER), None)
        body = last_user.content if last_user else ""
        return f"{self.prefix} {body}".strip()

    def _usage(self, messages: Sequence[Message], completion: str) -> Usage:
        return Usage(
            prompt_tokens=count_message_tokens(m.content for m in messages),
            completion_tokens=count_tokens(completion),
        )

    # --- LLMProvider API -------------------------------------------------------------------
    def complete(self, messages: Sequence[Message], *, model: str, **options: Any) -> LLMResponse:
        self._maybe_fail()
        if self.latency:
            time.sleep(self.latency)
        text = self._reply_text(messages)
        return LLMResponse(
            content=text,
            model=model,
            usage=self._usage(messages, text),
            finish_reason="stop",
            raw={"provider": self.name, "options": options},
        )

    def stream(
        self, messages: Sequence[Message], *, model: str, **options: Any
    ) -> Iterator[StreamChunk]:
        self._maybe_fail()
        text = self._reply_text(messages)
        words = text.split(" ")
        for i, word in enumerate(words):
            if self.stream_delay:
                time.sleep(self.stream_delay)
            piece = word if i == 0 else " " + word
            yield StreamChunk(delta=piece)
        yield StreamChunk(done=True, usage=self._usage(messages, text))
