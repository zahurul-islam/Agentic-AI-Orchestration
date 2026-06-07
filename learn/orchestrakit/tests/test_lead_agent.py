# OrchestraKit · Chapter 4 — Single-Agent Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Unit tests for the LeadAgent — the LLM-routed "router + skills" single agent of Chapter 4.

These assert the routing/fallback contract directly (the LangGraph ``research_agent`` of the
chapter is tested separately under ``learn/ch04-single-agent-architecture/tests``):
  - a route hit runs the chosen skill and reports it on both ``routed_to`` and ``skill_used``;
  - a route miss (``none``) falls back to a direct LLM answer with ``skill_used is None``;
  - the liberal parse accepts a skill name embedded in a longer reply.
"""

from __future__ import annotations

from orchestrakit.agents.lead import LeadAgent
from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.skills.base import Skill, SkillContext, SkillResult
from orchestrakit.skills.registry import SkillRegistry


class _EchoSkill(Skill):
    """A deterministic, model-free skill so we test routing, not skill internals."""

    def run(self, task: str, ctx: SkillContext) -> SkillResult:
        return SkillResult(
            output=f"{self.name}:{task}", skill=self.name, metadata={"via": self.name}
        )


def _registry() -> SkillRegistry:
    return SkillRegistry(
        [
            _EchoSkill("outline", "Produce a research outline for a topic."),
            _EchoSkill("summarize", "Summarize a block of text."),
        ]
    )


def _lead(*replies: str) -> LeadAgent:
    client = LLMClient(ScriptedProvider(list(replies)), model="scripted")
    return LeadAgent("lead", client, _registry())


def test_route_hit_runs_the_chosen_skill() -> None:
    result = _lead("outline").run("a topic")
    assert result.routed_to == "outline"
    assert result.skill_used == "outline"
    assert result.answer == "outline:a topic"
    assert result.metadata == {"via": "outline"}


def test_route_miss_falls_back_to_direct_answer() -> None:
    # Router replies "none" → no skill; second reply is the direct fallback answer.
    result = _lead("none", "a direct answer").run("something off-menu")
    assert result.routed_to is None
    assert result.skill_used is None
    assert result.answer == "a direct answer"


def test_liberal_parse_accepts_name_embedded_in_a_longer_reply() -> None:
    result = _lead("I think the best skill is summarize here.").run("text to compress")
    assert result.routed_to == "summarize"
    assert result.skill_used == "summarize"
    assert result.answer == "summarize:text to compress"
