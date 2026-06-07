# OrchestraKit · Chapter 10 — AutoGen Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 10 — the conversation-centered debate on real AutoGen (AG2).

Requires AG2 (Python <= 3.12):  pip install -r requirements.txt
Deterministic and offline: each debater returns a scripted reply via ``register_reply`` (no LLM
call), so the genuine GroupChat runs with no API key and no network. On an environment without AG2
the whole module skips.
"""

from __future__ import annotations

import pytest

pytest.importorskip("autogen")

from debate import ROLES, build_debate, make_debater, run_debate  # noqa: E402


def test_debate_runs_propose_critique_resolve_in_order():
    out = run_debate("should we migrate to microservices?")
    debaters = [name for name, _ in out["transcript"] if name in ROLES]
    assert debaters == ["proposer", "critic", "resolver"]      # round-robin order
    assert out["resolution"].startswith("RESOLVE")             # the resolver's final word


def test_three_debater_roles_in_the_group_chat():
    manager = build_debate([make_debater(role, role, script="x") for role in ROLES])
    assert [agent.name for agent in manager.groupchat.agents] == list(ROLES)


def test_round_robin_speaker_selection():
    manager = build_debate([make_debater(role, role, script="x") for role in ROLES])
    assert manager.groupchat.speaker_selection_method == "round_robin"


def test_debate_terminates_early_when_consensus_is_reached():
    # the resolver's default script ends with the "TERMINATE" marker → the chat stops after it,
    # well before max_round, instead of looping for the full budget.
    out = run_debate("should we migrate to microservices?")
    speakers = [name for name, _ in out["transcript"] if name in ROLES]
    assert speakers == ["proposer", "critic", "resolver"]   # stopped right after the resolver
    assert "TERMINATE" in out["resolution"]


def test_no_consensus_runs_past_one_round():
    # if no message ever contains the terminator, the chat keeps going (bounded by max_round)
    scripts = {role: f"{role}: still debating, no decision yet." for role in ROLES}
    out = run_debate("hard question", scripts=scripts)
    speakers = [name for name, _ in out["transcript"] if name in ROLES]
    assert len(speakers) > len(ROLES)        # it kept looping past one round (no early stop)


def test_no_consensus_terminates_by_budget_not_by_marker():
    # The §10.3/§10.8 property: with no consensus the run stops by budget exhaustion (max_round, R),
    # NOT by an early TERMINATE. Pin a small budget so the bound is the *only* thing that can stop it.
    max_round = 6
    scripts = {role: f"{role}: still debating, no decision yet." for role in ROLES}
    out = run_debate("hard question", scripts=scripts, max_round=max_round)
    # no message ever signalled consensus → dynamic termination did NOT fire
    assert not any("TERMINATE" in content for _, content in out["transcript"])
    # the chat ran to the safety budget: the manager seeds turn 0, then fills the remaining rounds
    assert len(out["transcript"]) == max_round
