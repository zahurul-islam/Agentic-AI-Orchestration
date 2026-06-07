# OrchestraKit · Chapter 5 — Introduction to Subagents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 5 — delegation with context isolation and merging."""

from __future__ import annotations

from delegate import DelegationReport, build_subagent, clip, delegate, run_team

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.core.message import Message
from orchestrakit.runtime.subagent import Subagent, SubagentResult, merge_result


def _client(text: str) -> LLMClient:
    return LLMClient(ScriptedProvider([text]), model="scripted")


def _make_client(name: str, task: str) -> LLMClient:
    # a deliberately long output, so compression visibly shrinks what reaches the lead's context
    return _client(f"[{name}] " + f"detailed findings on {task}. " * 8)


SUBTASKS = [("historian", "history"), ("analyst", "trends"), ("forecaster", "future")]


# --- the building block ---------------------------------------------------------------------
def test_build_subagent_returns_a_subagent():
    sub = build_subagent("researcher", _client("ok"))
    assert isinstance(sub, Subagent) and sub.name == "researcher"


def test_single_delegation_runs_in_isolation_with_its_own_budget():
    result = delegate("summarize agentic AI", name="researcher")
    assert "delegated task" in result.output
    assert result.usage.total_tokens > 0


# --- the team: isolation + merge ------------------------------------------------------------
def test_run_team_delegates_each_subtask_and_merges_one_note_each():
    report = run_team(SUBTASKS, make_client=_make_client)
    assert isinstance(report, DelegationReport)
    assert len(report.results) == 3
    assert len(report.history) == 3                       # one merged note per subagent
    for note, (name, _task) in zip(report.history, SUBTASKS):
        assert note.content.startswith(f"[subagent:{name}]")


def test_isolation_keeps_subagent_cost_out_of_the_lead_context():
    report = run_team(SUBTASKS, make_client=_make_client)
    # the subagents burned real tokens, but only compact notes entered the lead's context
    assert report.subagent_tokens > 0
    raw_total = sum(len(r.output) for r in report.results)
    assert report.context_chars < raw_total               # compression shrank what was merged


def test_compression_bounds_each_merged_note():
    report = run_team(SUBTASKS, make_client=_make_client, compress=lambda t: clip(t, 40))
    for note in report.history:
        payload = note.content.split("] ", 1)[1]
        assert len(payload) <= 40


def test_clip_leaves_short_text_untouched_and_truncates_long_text():
    assert clip("short", 80) == "short"
    assert clip("x" * 200, 50).endswith("…") and len(clip("x" * 200, 50)) == 50


# --- the robustness contract: a bad worker cannot corrupt the lead context ------------------
def test_merge_result_rejects_an_empty_worker_output():
    # an empty result must not append a silent "[subagent:x] " note to the lead history
    lead = Message.system("lead")
    history = [lead]
    merged = merge_result(history, SubagentResult("ghost", "task", ""))
    assert merged[-1].content == "[subagent:ghost] (no result)"
    assert history == [lead]   # prior history is never mutated (new list returned)
