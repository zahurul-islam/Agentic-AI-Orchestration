# OrchestraKit · Chapter 3 — Core Agent Patterns
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Self-Reflection — draft, critique, revise.

A single LLM pass is a first draft. The Reflection pattern adds a second voice: the model critiques
its own output against the task, then revises. Repeat until the critic is satisfied or you hit a
round budget. It costs more tokens, but for tasks where quality matters more than latency —
writing the final report in our Research-to-Report app, for instance — it measurably reduces errors
and omissions.

We implement critic and reviser as separate prompts on the *same* client. (In Chapter 6 we'll see
that splitting them into two distinct *agents* with different personas is often even stronger — but
the mechanism is identical.)
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.llm_agent import LLMAgent
from orchestrakit.core.message import Message

_APPROVAL_TOKEN = "APPROVED"

_CRITIC_SYSTEM = (
    "You are a demanding reviewer. Critique the draft against the task: point out errors, missing "
    "pieces, and weak spots, as a short bulleted list. If the draft fully and correctly answers "
    f"the task, reply with exactly the single word {_APPROVAL_TOKEN} and nothing else."
)
_REVISER_SYSTEM = (
    "You are a careful editor. Rewrite the draft to address every point in the critique while "
    "staying faithful to the task. Output only the improved version, with no preamble."
)


@dataclass(frozen=True, slots=True)
class ReflectionRound:
    draft: str
    critique: str
    revised: str | None  # None when the critic approved (no revision needed)


@dataclass(frozen=True, slots=True)
class ReflectionResult:
    answer: str
    rounds: list[ReflectionRound] = field(default_factory=list)
    stopped_reason: str = "approved"  # "approved" | "max_rounds"


class ReflectionAgent(LLMAgent):
    def __init__(
        self, name: str, client: LLMClient, *, max_rounds: int = 2, system_prompt: str | None = None
    ) -> None:
        self.max_rounds = max_rounds
        super().__init__(
            name=name,
            client=client,
            system_prompt=system_prompt or "You are a helpful, precise assistant.",
        )

    # --- helpers ---------------------------------------------------------------------------
    @staticmethod
    def _approved(critique: str) -> bool:
        return critique.strip().upper().startswith(_APPROVAL_TOKEN)

    def _critique(self, task: str, draft: str) -> str:
        msgs = [
            Message.system(_CRITIC_SYSTEM),
            Message.user(f"TASK:\n{task}\n\nDRAFT:\n{draft}"),
        ]
        return self.client.complete(msgs).content

    def _revise(self, task: str, draft: str, critique: str) -> str:
        msgs = [
            Message.system(_REVISER_SYSTEM),
            Message.user(f"TASK:\n{task}\n\nDRAFT:\n{draft}\n\nCRITIQUE:\n{critique}"),
        ]
        return self.client.complete(msgs).content

    # --- the loop --------------------------------------------------------------------------
    def run(self, task: str, history: Sequence[Message] = ()) -> ReflectionResult:
        draft = self.client.complete(self.perceive(task, history)).content
        rounds: list[ReflectionRound] = []

        for _ in range(self.max_rounds):
            critique = self._critique(task, draft)
            if self._approved(critique):
                rounds.append(ReflectionRound(draft=draft, critique=critique, revised=None))
                return ReflectionResult(answer=draft, rounds=rounds, stopped_reason="approved")
            revised = self._revise(task, draft, critique)
            rounds.append(ReflectionRound(draft=draft, critique=critique, revised=revised))
            draft = revised

        return ReflectionResult(answer=draft, rounds=rounds, stopped_reason="max_rounds")
