# OrchestraKit · Chapter 7 — Swarm AI Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 7 — the decentralized handoff swarm on real LangGraph.

Deterministic and offline (a ScriptedProvider fixes each agent's handle/handoff decision) but the
genuine ``langgraph`` runtime. Requires the chapter's requirements.txt (LangGraph).
"""

from __future__ import annotations

import operator
import typing

from support_swarm import AGENTS, SwarmState, build_support_swarm, run_swarm

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.scripted import ScriptedProvider


def _run(script, query="case"):
    client = LLMClient(ScriptedProvider(list(script)), model="scripted")
    return run_swarm(query, client=client)


def test_case_is_handed_off_then_resolved():
    final = run_swarm("I was double charged on my invoice")    # default: triage → billing → answer
    assert final["trace"] == ["triage", "billing"]
    assert final["active"] == "DONE"
    assert final["answer"].strip()
    assert "Escalated" not in final["answer"]


def test_multi_hop_handoff_chain():
    final = _run(["HANDOFF: technical", "HANDOFF: billing", "ANSWER: fixed"])
    assert final["trace"] == ["triage", "technical", "billing"]   # the case bounced across the swarm
    assert final["answer"] == "fixed"


def test_cycle_is_detected_and_escalated():
    # triage → technical, then technical tries to hand BACK to triage (already in the trace) → escalate
    final = _run(["HANDOFF: technical", "HANDOFF: triage"])
    assert final["trace"] == ["triage", "technical"]
    assert "Escalated" in final["answer"]
    assert final["active"] == "DONE"


def test_dead_end_handoff_escalates():
    # triage names no real peer → no fit → escalate
    final = _run(["HANDOFF: nobody-here"])
    assert "Escalated" in final["answer"]


def test_trace_uses_an_add_reducer():
    hints = typing.get_type_hints(SwarmState, include_extras=True)
    ann = hints["trace"]
    assert operator.add in getattr(ann, "__metadata__", ()), (
        "trace must be Annotated[list, operator.add] so the handoff path accumulates")


def test_swarm_has_all_specialists_and_an_escalation_node():
    app = build_support_swarm(LLMClient(ScriptedProvider(["ANSWER: ok"]), model="scripted"))
    names = set(app.get_graph().nodes)
    assert set(AGENTS) <= names           # triage, billing, technical
    assert "escalate" in names            # the escalation exit
