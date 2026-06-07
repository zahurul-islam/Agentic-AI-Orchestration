# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""LLMAgent — an Agent whose `reason` step is a real language model.

This is the moment the framework grows a brain. In Chapter 1 `reason` was hand-written Python; now
it delegates to an `LLMClient`. Crucially, **the Agent interface does not change** — `perceive`
and `act` are inherited untouched. That is the payoff of getting the abstraction right in
Chapter 1: adding intelligence is a subclass, not a rewrite.

Every capable agent in later chapters (ReAct, Reflection, LeadAgent, the research specialists)
inherits from `LLMAgent`, so it automatically gets retries, token accounting, and provider
swappability for free.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence

from orchestrakit.core.agent import Agent
from orchestrakit.core.llm import LLMClient, StreamChunk
from orchestrakit.core.message import Message


class LLMAgent(Agent):
    """A general single-shot LLM agent. `reason` asks the model; `act` emits the answer."""

    def __init__(self, name: str, client: LLMClient, system_prompt: str | None = None) -> None:
        super().__init__(name=name, system_prompt=system_prompt)
        self.client = client

    def reason(self, messages: Sequence[Message]) -> str:
        """The policy π: send the perceived context to the model and return its text."""
        response = self.client.complete(messages)
        return response.content

    def stream_step(
        self, observation: str, history: Sequence[Message] = ()
    ) -> Iterator[StreamChunk]:
        """Like `step`, but yields tokens as they arrive — for live dashboards (Chapter 4+)."""
        messages = self.perceive(observation, history)
        yield from self.client.stream(messages)
