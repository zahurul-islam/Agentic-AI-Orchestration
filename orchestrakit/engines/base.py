# OrchestraKit · Chapters 8–10 — Framework engines (LangGraph / CrewAI / AutoGen)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""The swappable backend interface for the Research-to-Report workflow.

Chapters 8–10 each re-express the SAME workflow on a different engine — our from-scratch graph,
LangGraph, CrewAI, AutoGen. To make them genuinely interchangeable, they all implement one tiny
protocol: `ResearchEngine.run(topic) -> ResearchOutcome`. The app (and the reader) can then swap
engines by name without touching anything downstream. This file is that contract.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class ResearchOutcome:
    """The normalized result of a research run, identical across every engine."""

    topic: str
    report: str
    sections: list[tuple[str, str]] = field(default_factory=list)  # (role, finding)
    engine: str = ""
    revisions: int = 0  # how many synthesis passes the engine's quality loop took
    tokens: int = 0


@runtime_checkable
class ResearchEngine(Protocol):
    name: str

    def run(self, topic: str) -> ResearchOutcome: ...
