# OrchestraKit · Chapter 4 — Single-Agent Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""LeadAgent — a single capable agent that selects and runs the right skill.

The LeadAgent is the brain of a single-agent system: given a task, it *routes* to the most
appropriate skill from its registry, runs it, and returns the result. If no skill fits, it falls
back to answering directly. This "router + skills" shape is the simplest useful architecture above
a bare ReAct agent, and it is the seed of true multi-agent orchestration: in Chapter 6 the same
routing idea becomes a Coordinator assigning work to *other agents* instead of skills.

Routing is itself an LLM call (the model picks a skill name), which keeps it flexible — adding a
skill needs no code change to the router. For determinism in tests we drive it with a
ScriptedProvider.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.llm_agent import LLMAgent
from orchestrakit.core.message import Message
from orchestrakit.skills.base import SkillContext
from orchestrakit.skills.registry import SkillRegistry
from orchestrakit.tools.registry import ToolRegistry

_ROUTER_SYSTEM = """You route a task to exactly one skill.

Available skills:
{skill_specs}

Reply with ONLY the name of the single best skill from this list: {skill_names}.
If none fit, reply with: none"""


@dataclass(frozen=True, slots=True)
class LeadResult:
    answer: str
    skill_used: str | None
    routed_to: str | None  # what the router chose (may differ from skill_used on a miss)
    metadata: dict[str, Any] = field(default_factory=dict)


class LeadAgent(LLMAgent):
    def __init__(
        self,
        name: str,
        client: LLMClient,
        skills: SkillRegistry,
        *,
        tools: ToolRegistry | None = None,
        system_prompt: str | None = None,
    ) -> None:
        super().__init__(
            name=name, client=client, system_prompt=system_prompt or "You are a capable lead agent."
        )
        self.skills = skills
        self.tools = tools

    # --- routing ---------------------------------------------------------------------------
    def route(self, task: str) -> str | None:
        """Ask the model which skill to use; return a valid skill name or None."""
        messages = [
            Message.system(
                _ROUTER_SYSTEM.format(
                    skill_specs=self.skills.render_specs(),
                    skill_names=", ".join(self.skills.names()) or "(none)",
                )
            ),
            Message.user(task),
        ]
        choice = self.client.complete(messages).content.strip().lower()
        # Be liberal in parsing: accept the name anywhere in the reply.
        for name in self.skills.names():
            if name.lower() in choice:
                return name
        return None

    # --- run -------------------------------------------------------------------------------
    def run(self, task: str, history: Sequence[Message] = ()) -> LeadResult:
        routed = self.route(task)
        ctx = SkillContext(client=self.client, tools=self.tools)

        if routed is not None:
            skill = self.skills.get(routed)
            assert skill is not None  # route() only returns registered names
            result = skill.run(task, ctx)
            return LeadResult(
                answer=result.output, skill_used=routed, routed_to=routed, metadata=result.metadata
            )

        # Fallback: no skill fit — answer directly with the base LLM.
        answer = self.client.complete(self.perceive(task, history)).content
        return LeadResult(answer=answer, skill_used=None, routed_to=None)
