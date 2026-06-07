# OrchestraKit · Chapter 1 — Introduction to Agentic AI
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""The Message type — the atomic unit of communication in OrchestraKit.

Everything an agent perceives or produces is a Message. Keeping a single, immutable
message type (instead of passing raw strings around) pays off later: tool calls, subagent
results, and inter-agent protocols all become "just messages with different roles."

Design rule (see the book's coding-style guide): messages are IMMUTABLE. You never mutate a
message in place; you derive a new one with `.replace(...)`. This keeps history trustworthy —
once a turn is recorded, nothing can silently rewrite it.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any


class Role(str, Enum):
    """Who produced a message. Mirrors the chat-completion roles used by LLM providers."""

    SYSTEM = "system"  # instructions / persona that frame the conversation
    USER = "user"  # input from the human or an upstream agent
    ASSISTANT = "assistant"  # output from an agent
    TOOL = "tool"  # the result of a tool call (chapter 3+)


@dataclass(frozen=True, slots=True)
class Message:
    """An immutable conversation turn.

    `frozen=True` makes instances read-only; `slots=True` keeps them small and fast since we
    will create a lot of them once multi-agent fan-out begins.
    """

    role: Role
    content: str
    name: str | None = None  # which agent/tool emitted this (useful once many agents talk)
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    created_at: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)

    # --- immutable update --------------------------------------------------------------
    def replace(self, **changes: Any) -> Message:
        """Return a NEW message with the given fields changed. Never mutate in place."""
        return replace(self, **changes)

    def with_metadata(self, **extra: Any) -> Message:
        """Return a new message whose metadata is merged with `extra` (no mutation)."""
        return replace(self, metadata={**self.metadata, **extra})

    # --- ergonomic constructors --------------------------------------------------------
    @classmethod
    def system(cls, content: str, **kw: Any) -> Message:
        return cls(role=Role.SYSTEM, content=content, **kw)

    @classmethod
    def user(cls, content: str, **kw: Any) -> Message:
        return cls(role=Role.USER, content=content, **kw)

    @classmethod
    def assistant(cls, content: str, **kw: Any) -> Message:
        return cls(role=Role.ASSISTANT, content=content, **kw)

    @classmethod
    def tool(cls, content: str, **kw: Any) -> Message:
        return cls(role=Role.TOOL, content=content, **kw)

    # --- representation ----------------------------------------------------------------
    def __str__(self) -> str:
        who = self.name or self.role.value
        return f"[{who}] {self.content}"
