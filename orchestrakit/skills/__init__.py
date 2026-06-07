# OrchestraKit · Chapter 4 — Single-Agent Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Skill plugin system: the Skill interface, ready-made kinds, the registry, and built-ins."""

from __future__ import annotations

from orchestrakit.skills.base import Skill, SkillContext, SkillResult
from orchestrakit.skills.builtins import default_skills
from orchestrakit.skills.kinds import LLMSkill, ToolSkill
from orchestrakit.skills.registry import SkillRegistry

__all__ = [
    "LLMSkill",
    "Skill",
    "SkillContext",
    "SkillRegistry",
    "SkillResult",
    "ToolSkill",
    "default_skills",
]
