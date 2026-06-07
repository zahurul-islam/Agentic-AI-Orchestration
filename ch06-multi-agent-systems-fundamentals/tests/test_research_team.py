# OrchestraKit · Chapter 6 — Multi-Agent Systems Fundamentals
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 6 — the parallel multi-agent team on real LangGraph.

Deterministic and offline (the analysts use OrchestraKit's EchoProvider), but the genuine
``langgraph`` runtime. Requires:  pip install -e ".[langgraph,dev]"  (or the chapter requirements.txt)
"""

from __future__ import annotations

import operator
import typing

from research_team import ANGLES, TeamState, build_research_team, run_team

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.echo import EchoProvider


def test_all_analysts_contribute_in_parallel():
    final = run_team("the economics of fusion power")
    roles = {role for role, _ in final["results"]}
    assert roles == {role for role, _ in ANGLES}      # every analyst fanned out and reported back
    assert len(final["results"]) == len(ANGLES)        # fan-in collected all of them
    assert final["report"].strip()                     # the aggregator produced a report


def test_results_uses_an_add_reducer():
    """Parallel analysts all write ``results`` in the same superstep, so it MUST be reduced
    (``Annotated[list, operator.add]``) or the writes would race / overwrite."""
    hints = typing.get_type_hints(TeamState, include_extras=True)
    ann = hints["results"]
    assert operator.add in getattr(ann, "__metadata__", ()), (
        "results must be Annotated[list, operator.add] so parallel analysts' findings merge")


def test_team_scales_to_an_arbitrary_number_of_analysts():
    """The wiring is data-driven: five angles → five parallel analysts, all merged."""
    angles = [(f"angle{i}", f"perspective {i}") for i in range(5)]
    final = run_team("topic", angles=angles)
    assert len(final["results"]) == 5
    assert {role for role, _ in final["results"]} == {role for role, _ in angles}


def test_report_sections_are_in_stable_role_order():
    """The aggregator sorts by role, so section order does not depend on which analyst finished first."""
    final = run_team("the economics of fusion power")
    report = final["report"]
    positions = [report.find(f"## {role}") for role, _ in sorted(ANGLES)]
    assert all(p >= 0 for p in positions)              # every section present
    assert positions == sorted(positions)              # and in sorted-by-role order


def test_graph_has_dispatch_analysts_and_aggregate():
    app = build_research_team(LLMClient(EchoProvider(), model="echo"))
    names = set(app.get_graph().nodes)
    expected = {"dispatch", "aggregate"} | {role for role, _ in ANGLES}
    assert expected <= names
