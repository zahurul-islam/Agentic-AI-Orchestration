# OrchestraKit · Chapter 4 — Single-Agent Architecture
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 4 — a multi-tool single-agent loop on real LangGraph.

Deterministic and offline: a ScriptedProvider drives the agent's decisions and the search corpus is
an offline stub — no network, no API key — yet the graph is the genuine ``langgraph`` runtime.
Requires:  pip install -e ".[langgraph,dev]"  (or this chapter's requirements.txt)
"""

from __future__ import annotations

import operator
import typing

from research_agent import (
    MAX_STEPS, ResearchAgentState, build_research_agent, route_agent, run_agent)

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.scripted import ScriptedProvider


def test_agent_uses_both_tools_then_answers():
    final = run_agent("how do agents work")            # scripted: SEARCH, CALC, then ANSWER
    assert final["steps"] == 3
    assert len(final["observations"]) == 2             # one search + one calc accumulated
    assert any(o.startswith("results for") for o in final["observations"])
    assert any(o.startswith("calc(") for o in final["observations"])
    assert final["summary"].strip()


def test_router_sends_each_verb_to_its_tool():
    assert route_agent({"action": "SEARCH: x", "steps": 1}) == "search"
    assert route_agent({"action": "CALC: 2+2", "steps": 1}) == "calc"
    assert route_agent({"action": "ANSWER: done", "steps": 1}) == "end"


def test_calc_tool_node_computes_into_working_memory():
    client = LLMClient(ScriptedProvider(["CALC: 24 * 7", "ANSWER: done"]), model="scripted")
    final = run_agent("compute", client=client)
    assert any("= 168" in o for o in final["observations"])


def test_observations_is_a_working_memory_reducer():
    hints = typing.get_type_hints(ResearchAgentState, include_extras=True)
    ann = hints["observations"]
    assert operator.add in getattr(ann, "__metadata__", ()), (
        "observations must be Annotated[list, operator.add] so each tool result is appended")


def test_step_budget_bounds_the_loop():
    forever = LLMClient(ScriptedProvider(["SEARCH: x"], loop=True), model="scripted")
    final = run_agent("q", client=forever)
    assert final["steps"] == MAX_STEPS                 # stopped exactly at the budget


def test_graph_has_agent_and_both_tool_nodes():
    app = build_research_agent(LLMClient(ScriptedProvider(["ANSWER: done"]), model="scripted"))
    names = set(app.get_graph().nodes)
    assert {"agent", "search", "calc"} <= names
