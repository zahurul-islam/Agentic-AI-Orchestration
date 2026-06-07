# OrchestraKit — package unit tests: short-term conversation memory
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Coverage tests for ConversationMemory (windowing, overflow, summary rendering)."""

from __future__ import annotations

from orchestrakit.core.message import Message, Role
from orchestrakit.memory.short_term import ConversationMemory


def _user_turns(n: int) -> list[Message]:
    return [Message.user(f"turn-{i}") for i in range(n)]


def test_add_and_len_track_every_turn():
    mem = ConversationMemory(max_turns=3)
    assert len(mem) == 0
    mem.add(Message.user("a"))
    mem.add(Message.user("b"))
    assert len(mem) == 2


def test_extend_appends_all_messages():
    mem = ConversationMemory(max_turns=10)
    mem.extend(_user_turns(4))
    assert len(mem) == 4


def test_recent_keeps_only_the_last_max_turns():
    mem = ConversationMemory(max_turns=2)
    mem.extend(_user_turns(5))  # turn-0 .. turn-4
    recent = mem.recent()
    assert [m.content for m in recent] == ["turn-3", "turn-4"]


def test_recent_returns_all_when_under_budget():
    mem = ConversationMemory(max_turns=10)
    mem.extend(_user_turns(3))
    assert [m.content for m in mem.recent()] == ["turn-0", "turn-1", "turn-2"]


def test_overflow_is_empty_when_within_budget():
    mem = ConversationMemory(max_turns=5)
    mem.extend(_user_turns(5))
    assert mem.overflow() == []


def test_overflow_returns_oldest_turns_outside_window():
    mem = ConversationMemory(max_turns=2)
    mem.extend(_user_turns(5))  # turn-0 .. turn-4
    overflow = mem.overflow()
    # The 3 oldest fall outside the 2-turn window.
    assert [m.content for m in overflow] == ["turn-0", "turn-1", "turn-2"]
    # recent + overflow partition the full history with no gap/overlap.
    assert len(overflow) + len(mem.recent()) == len(mem)


def test_history_without_summary_is_just_recent_turns():
    mem = ConversationMemory(max_turns=2)
    mem.extend(_user_turns(4))
    hist = mem.history()
    assert all(m.role is Role.USER for m in hist)
    assert [m.content for m in hist] == ["turn-2", "turn-3"]


def test_history_prepends_a_system_summary_when_set():
    mem = ConversationMemory(max_turns=2)
    mem.extend(_user_turns(4))
    mem.set_summary("earlier we discussed widgets")
    hist = mem.history()
    assert hist[0].role is Role.SYSTEM
    assert "earlier we discussed widgets" in hist[0].content
    # Summary is prepended; the recent turns still follow it.
    assert [m.content for m in hist[1:]] == ["turn-2", "turn-3"]


def test_summary_passed_at_construction_is_rendered():
    mem = ConversationMemory(max_turns=5, summary="seeded summary")
    mem.add(Message.user("hi"))
    hist = mem.history()
    assert hist[0].role is Role.SYSTEM and "seeded summary" in hist[0].content


def test_set_summary_overwrites_previous_summary():
    mem = ConversationMemory(max_turns=5, summary="old")
    mem.set_summary("new")
    assert mem.summary == "new"
    assert "new" in mem.history()[0].content
