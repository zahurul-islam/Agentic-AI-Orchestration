# OrchestraKit · Chapter 4 — Single-Agent Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Built-in skills for the Research-to-Report app. These grow over the coming chapters."""

from __future__ import annotations

from orchestrakit.skills.base import Skill
from orchestrakit.skills.kinds import LLMSkill, ToolSkill
from orchestrakit.tools.builtins import calculator

outline = LLMSkill(
    name="outline",
    description="Produce a structured research outline (sections + key questions) for a topic.",
    system_prompt=(
        "You are a meticulous research planner. Given a topic, produce a concise outline: 4-6 "
        "sections, each with one or two key questions to investigate. Use markdown headings."
    ),
    template="Create a research outline for this topic:\n\n{task}",
)

summarize = LLMSkill(
    name="summarize",
    description="Summarize a block of text into a few clear sentences.",
    system_prompt=(
        "You are a precise summarizer. Produce a faithful, concise summary that preserves the key "
        "claims and any numbers. Do not add information that is not in the source."
    ),
    template="Summarize the following:\n\n{task}",
)

answer = LLMSkill(
    name="answer",
    description="Answer a general question directly and concisely.",
    system_prompt="You are a helpful, accurate assistant. Answer concisely.",
)

calculate = ToolSkill(
    calculator,
    name="calculate",
    description="Evaluate an arithmetic expression, e.g. '24 * 7 + 3'.",
)


def default_skills() -> list[Skill]:
    """The starter skill set the Research-to-Report LeadAgent ships with."""
    return [outline, summarize, answer, calculate]
