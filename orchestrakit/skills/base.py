# OrchestraKit · Chapter 4 — Single-Agent Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Skills — composable, higher-level capabilities for a capable agent.

A **tool** (Chapter 3) is a deterministic function: string in, string out, no model. A **skill** is
the next layer up: a *named, model-powered capability* — "outline a research topic," "summarize
this text," "fact-check this claim." A skill may call the LLM, use tools, or even run its own
reasoning loop. The point is that a skill is a self-contained unit of competence you can plug into
an agent, hand to a teammate, or test in isolation.

This mirrors how real assistants are extended: you don't teach the base model new tricks, you give
it a library of skills it can select among. Our `LeadAgent` (this chapter) does exactly that —
routes each task to the right skill.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from orchestrakit.core.llm import LLMClient
from orchestrakit.tools.registry import ToolRegistry


@dataclass(frozen=True, slots=True)
class SkillContext:
    """What a skill is allowed to use while running: the model, and (optionally) tools."""

    client: LLMClient
    tools: ToolRegistry | None = None


@dataclass(frozen=True, slots=True)
class SkillResult:
    """The output of running a skill, plus which skill produced it."""

    output: str
    skill: str
    metadata: dict[str, Any] = field(default_factory=dict)


class Skill(ABC):
    """Base class for a pluggable capability."""

    def __init__(self, name: str, description: str) -> None:
        self.name = name
        self.description = description

    @abstractmethod
    def run(self, task: str, ctx: SkillContext) -> SkillResult:
        """Execute the skill on `task`, using the model/tools in `ctx`."""
        raise NotImplementedError

    def spec(self) -> str:
        """One-line spec rendered into the LeadAgent's routing prompt."""
        return f"- {self.name}: {self.description}"

    def __repr__(self) -> str:
        return f"<{type(self).__name__} name={self.name!r}>"
