# OrchestraKit · Chapter 1 — Introduction to Agentic AI
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""The Agent interface — the single most important abstraction in OrchestraKit.

An *agent* is anything that can PERCEIVE its situation, REASON about what to do, and ACT.
That three-beat loop is the whole definition. Chatbots stop after "reason → reply"; agents
close the loop by acting on the world and perceiving the result of that action.

We encode the loop as three methods so it is impossible to forget a beat:

    perceive(observation, history) -> messages   # turn the world into context
    reason(messages)              -> reasoning    # decide what to do (an LLM, later)
    act(reasoning)                -> Message       # produce an output / effect

`step()` runs exactly one perceive→reason→act cycle. Multi-step agents (ReAct, chapter 3)
will call `step` in a loop until a stop condition is met. Subclasses only MUST implement
`reason` — everything else has a sensible default they can override.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from .message import Message


class Agent(ABC):
    """Abstract base class for every agent in the framework."""

    def __init__(self, name: str, system_prompt: str | None = None) -> None:
        self.name = name
        self.system_prompt = system_prompt

    # --- PERCEIVE ----------------------------------------------------------------------
    def perceive(
        self,
        observation: str,
        history: Sequence[Message] = (),
    ) -> list[Message]:
        """Assemble the context the agent will reason over.

        The default builds: [system prompt?] + [prior history] + [the new observation].
        Override this to inject memory, retrieved documents (RAG, chapter 12), or tool specs.
        """
        messages: list[Message] = []
        if self.system_prompt:
            messages.append(Message.system(self.system_prompt))
        messages.extend(history)
        messages.append(Message.user(observation))
        return messages

    # --- REASON ------------------------------------------------------------------------
    @abstractmethod
    def reason(self, messages: Sequence[Message]) -> str:
        """Decide what to say/do given the perceived context.

        This is the agent's "brain." In chapter 1 it is hand-written logic; from chapter 2 on
        it is an LLM call via the LLMClient. It returns the raw reasoning/answer as text.
        """
        raise NotImplementedError

    # --- ACT ---------------------------------------------------------------------------
    def act(self, reasoning: str) -> Message:
        """Turn reasoning into an effect. By default the effect is "emit an assistant message."

        Later agents override this to call tools, spawn subagents, or write to a store.
        """
        return Message.assistant(reasoning, name=self.name)

    # --- one full loop -----------------------------------------------------------------
    def step(self, observation: str, history: Sequence[Message] = ()) -> Message:
        """Run a single perceive → reason → act cycle and return the resulting Message."""
        messages = self.perceive(observation, history)
        reasoning = self.reason(messages)
        return self.act(reasoning)

    def __repr__(self) -> str:  # helpful in logs once many agents exist
        return f"<{type(self).__name__} name={self.name!r}>"
