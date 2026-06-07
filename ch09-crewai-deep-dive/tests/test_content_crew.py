# OrchestraKit · Chapter 9 — CrewAI Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 9 — the role-and-task content crew on real CrewAI.

Requires CrewAI (Python <= 3.12):  pip install -r requirements.txt
Deterministic and offline: each agent is given a ``ScriptedLLM`` (a CrewAI ``BaseLLM`` that returns
canned text), so the genuine crew runs with no API key and no network. On an environment without
CrewAI the whole module skips.
"""

from __future__ import annotations

import pytest

pytest.importorskip("crewai")

from content_crew import (  # noqa: E402
    ROLES, ScriptedLLM, build_content_crew, build_hierarchical_crew, run_crew, run_hierarchical)

try:
    from crewai import Process  # noqa: E402
except Exception:  # pragma: no cover
    Process = None


def _llms():
    return {role: ScriptedLLM("x") for role in ROLES}


def test_crew_runs_sequentially_to_a_final_piece():
    out = run_crew("the future of agentic AI")
    assert set(out["by_role"]) == set(ROLES)                 # every specialist produced output
    assert out["by_role"]["writer"].startswith("A first draft")
    assert "FINAL" in out["final"]                            # the crew's result is the editor's piece


def test_three_specialist_roles():
    crew = build_content_crew(_llms())
    assert {agent.role for agent in crew.agents} == set(ROLES)


def test_process_is_sequential_and_tasks_chain():
    crew = build_content_crew(_llms())
    assert crew.process == Process.sequential
    assert len(crew.tasks) == 3                               # writer → reviewer → editor
    assert crew.tasks[-1].context, "the editor task should receive the prior task as context"


def test_hierarchical_crew_has_a_manager_and_the_same_specialists():
    crew = build_hierarchical_crew(_llms(), ScriptedLLM("manage"))
    assert crew.process == Process.hierarchical
    assert {agent.role for agent in crew.agents} == set(ROLES)  # same specialists, different process
    assert crew.manager_llm is not None                         # a manager coordinates them


def test_hierarchical_run_produces_a_final_piece():
    out = run_hierarchical("agentic AI")
    assert out["final"].strip()                                 # the manager-coordinated crew produced output
    assert "hierarchical" in out["process"].lower()


def test_hierarchical_costs_strictly_more_than_sequential():
    """The central cost claim (§9.5 / Exercise 9.7): a manager that actually delegates spends
    its own LLM calls *plus* the worker calls it triggers — strictly more than the flat pipeline."""
    seq = run_crew("agentic AI")
    hier = run_hierarchical("agentic AI")

    assert hier["manager_calls"] >= 1                            # the manager really ran
    assert hier["worker_calls"] >= 1                             # ...and routed to specialists
    assert hier["calls"] > seq["calls"]                          # so hierarchical costs strictly more
