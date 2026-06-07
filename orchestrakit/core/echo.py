# OrchestraKit · Chapter 1 — Introduction to Agentic AI
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""EchoAgent — the simplest possible concrete Agent.

It has no LLM and needs no API key, so the framework is runnable from the very first chapter.
Its `reason` step is deterministic: it reflects the last user observation back. Trivial, yes —
but it proves the perceive→reason→act loop end to end, and it gives our tests something with a
predictable output. Chapter 2 swaps the body of `reason` for a real LLM call.
"""

from __future__ import annotations

from collections.abc import Sequence

from .agent import Agent
from .message import Message, Role


class EchoAgent(Agent):
    """An agent whose 'reasoning' is to echo the most recent user message."""

    def __init__(self, name: str = "echo") -> None:
        super().__init__(name=name, system_prompt="You are a minimal echo agent.")

    def reason(self, messages: Sequence[Message]) -> str:
        last_user = next(
            (m for m in reversed(messages) if m.role is Role.USER),
            None,
        )
        if last_user is None:
            return "I didn't perceive anything to respond to."
        return f"You said: {last_user.content!r}. (Echoed by agent {self.name!r}.)"
