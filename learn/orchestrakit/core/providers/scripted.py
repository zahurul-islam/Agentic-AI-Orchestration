# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""ScriptedProvider — a provider that returns pre-written completions in order.

Multi-step agents (ReAct, Reflection) are hard to test with a real model: the output is
non-deterministic and costs money. The fix is a *test double* that hands back a fixed script of
completions, one per call. This lets us assert the exact control flow — "given these model
outputs, did the agent call the right tool, feed back the observation, and stop correctly?" —
deterministically and offline.

This is the single most useful object for testing agent orchestration, and you will see it in
nearly every test file from here on.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from orchestrakit.core.llm import LLMError, LLMProvider, LLMResponse, Usage
from orchestrakit.core.message import Message
from orchestrakit.core.tokens import count_message_tokens, count_tokens


class ScriptedProvider(LLMProvider):
    """Return `responses[i]` on the i-th `complete` call.

    Parameters
    ----------
    responses: the completions to return, in order.
    loop: if True, wrap around to the start when the script is exhausted; if False (default),
          raise `LLMError` so a test fails loudly when the agent makes more calls than expected.
    """

    name = "scripted"

    def __init__(self, responses: Sequence[str], *, loop: bool = False) -> None:
        self.responses = list(responses)
        self.loop = loop
        self.calls = 0

    def complete(self, messages: Sequence[Message], *, model: str, **options: Any) -> LLMResponse:
        if self.calls >= len(self.responses):
            if not self.loop:
                raise LLMError(
                    f"ScriptedProvider exhausted after {self.calls} calls "
                    f"(script had {len(self.responses)} responses)"
                )
            self.calls = 0
        text = self.responses[self.calls % len(self.responses)]
        self.calls += 1
        return LLMResponse(
            content=text,
            model=model,
            usage=Usage(
                prompt_tokens=count_message_tokens(m.content for m in messages),
                completion_tokens=count_tokens(text),
            ),
            finish_reason="stop",
            raw={"provider": self.name, "call": self.calls},
        )
