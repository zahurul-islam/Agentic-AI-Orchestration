# OrchestraKit · Chapter 4 — Single-Agent Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Two ready-made skill kinds that cover most cases declaratively.

- `LLMSkill`  : a capability defined by a system prompt + a task template. Most skills are this.
- `ToolSkill` : wraps a deterministic Tool as a skill, so tools and skills share one interface.

Defining a new capability is then usually a one-liner — see `skills/builtins.py`.
"""

from __future__ import annotations

from orchestrakit.core.message import Message
from orchestrakit.skills.base import Skill, SkillContext, SkillResult
from orchestrakit.tools.base import Tool


class LLMSkill(Skill):
    """A skill implemented as a single LLM call with a fixed persona and task template."""

    def __init__(
        self, name: str, description: str, system_prompt: str, template: str = "{task}"
    ) -> None:
        super().__init__(name=name, description=description)
        self.system_prompt = system_prompt
        self.template = template

    def run(self, task: str, ctx: SkillContext) -> SkillResult:
        messages = [
            Message.system(self.system_prompt),
            Message.user(self.template.format(task=task)),
        ]
        response = ctx.client.complete(messages)
        return SkillResult(
            output=response.content,
            skill=self.name,
            metadata={"tokens": response.usage.total_tokens},
        )


class ToolSkill(Skill):
    """Expose a deterministic Tool through the Skill interface (no model call)."""

    def __init__(self, tool: Tool, name: str | None = None, description: str | None = None) -> None:
        super().__init__(name=name or tool.name, description=description or tool.description)
        self.tool = tool

    def run(self, task: str, ctx: SkillContext) -> SkillResult:
        # Prefer the registry path (policy/audit hooks in Chapter 15); fall back to direct call.
        if ctx.tools is not None and self.tool.name in ctx.tools:
            output = ctx.tools.call(self.tool.name, task)
        else:
            output = self.tool.run(task)
        return SkillResult(output=output, skill=self.name, metadata={"tool": self.tool.name})
