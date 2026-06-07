# OrchestraKit · Chapter 10 — AutoGen Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""AutoGen's model, from scratch — agents that converse to get work done.

LangGraph thinks in graphs (Ch.8); CrewAI thinks in task pipelines (Ch.9); **AutoGen thinks in
conversations.** A set of agents share one transcript and take turns speaking. A *speaker selector*
decides who goes next (round-robin by default; AutoGen can also let a manager LLM pick). The chat
runs until an agent emits a termination signal or a round budget is hit, and the transcript itself
is the work product.

The distinctive properties vs. a crew pipeline: every agent sees the *entire shared transcript* (not
just the previous step's output), turns can revisit the same speaker, and termination is *dynamic* —
an agent can decide the conversation is done by saying so. We rebuild that here; the real `autogen`
adapter (engines/autogen_engine.py) maps onto the identical idea.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.message import Message


class ConversableAgent:
    """An agent that contributes a turn to a shared conversation, given its persona."""

    def __init__(self, name: str, system_prompt: str, client: LLMClient) -> None:
        self.name = name
        self.system_prompt = system_prompt
        self.client = client

    def respond(self, transcript: Sequence[Message]) -> Message:
        messages = [Message.system(self.system_prompt), *transcript]
        reply = self.client.complete(messages).content
        return Message.assistant(reply, name=self.name)


@dataclass(frozen=True, slots=True)
class ConversationResult:
    transcript: list[Message] = field(default_factory=list)
    final: str = ""
    rounds: int = 0
    terminated: bool = False  # True if a termination signal stopped it before max_rounds

    @property
    def speakers(self) -> list[str]:
        return [m.name or m.role.value for m in self.transcript if m.role.value == "assistant"]


def round_robin(
    agents: Sequence[ConversableAgent],
) -> Callable[[int, Sequence[Message]], ConversableAgent]:
    """Default speaker selector: cycle through the agents in order."""
    return lambda turn, transcript: agents[turn % len(agents)]


class GroupChat:
    """Runs a turn-taking conversation among agents over one shared transcript."""

    def __init__(
        self,
        agents: Sequence[ConversableAgent],
        *,
        max_rounds: int = 4,
        terminate_on: str = "TERMINATE",
        select_speaker: Callable[[int, Sequence[Message]], ConversableAgent] | None = None,
    ) -> None:
        if not agents:
            raise ValueError("a group chat needs at least one agent")
        self.agents = list(agents)
        self.max_rounds = max_rounds
        self.terminate_on = terminate_on
        self.select_speaker = select_speaker or round_robin(self.agents)

    def run(self, task: str) -> ConversationResult:
        transcript: list[Message] = [Message.user(task)]
        terminated = False
        turn = 0
        for turn in range(self.max_rounds):
            speaker = self.select_speaker(turn, transcript)
            reply = speaker.respond(transcript)
            transcript.append(reply)
            if self.terminate_on and self.terminate_on in reply.content:
                terminated = True
                break
        # The "final" answer is the last substantive (assistant) message.
        final = next((m.content for m in reversed(transcript) if m.role.value == "assistant"), "")
        return ConversationResult(
            transcript=transcript, final=final, rounds=turn + 1, terminated=terminated
        )
