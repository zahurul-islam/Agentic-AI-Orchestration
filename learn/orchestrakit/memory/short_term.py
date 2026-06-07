# OrchestraKit · Chapter 12 — Memory & Context Engineering
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Short-term memory — the running conversation an agent carries within a session.

This is the *other* kind of memory (the vector store is long-term). It holds the recent turns and,
crucially, keeps them within a budget: a context window is finite (Chapter 2), so a long chat must
be *windowed* — keep the last N turns verbatim and optionally fold the rest into a running summary.
That windowing IS context engineering: deciding what the model should still be able to see.
"""

from __future__ import annotations

from collections.abc import Iterable

from orchestrakit.core.message import Message


class ConversationMemory:
    """A capped buffer of conversation turns, with optional summarization of overflow."""

    def __init__(self, *, max_turns: int = 20, summary: str = "") -> None:
        self.max_turns = max_turns
        self.summary = summary
        self._turns: list[Message] = []

    def add(self, message: Message) -> None:
        self._turns.append(message)

    def extend(self, messages: Iterable[Message]) -> None:
        self._turns.extend(messages)

    def __len__(self) -> int:
        return len(self._turns)

    def recent(self) -> list[Message]:
        """The last `max_turns` turns — what stays verbatim in context."""
        return self._turns[-self.max_turns :]

    def overflow(self) -> list[Message]:
        """Older turns that fell outside the window (candidates for summarization)."""
        if len(self._turns) <= self.max_turns:
            return []
        return self._turns[: len(self._turns) - self.max_turns]

    def history(self) -> list[Message]:
        """What to feed the agent: [summary?] + recent turns."""
        out: list[Message] = []
        if self.summary:
            out.append(Message.system(f"Summary of earlier conversation: {self.summary}"))
        out.extend(self.recent())
        return out

    def set_summary(self, summary: str) -> None:
        self.summary = summary
