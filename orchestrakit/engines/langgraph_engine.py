# OrchestraKit · Chapter 8 — LangGraph Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Research-to-Report on real LangGraph — the SAME flow, expressed in LangGraph's API.

Compare this side by side with `native_graph.py`: the node functions are *identical* (they come
from the shared `ResearchFlow`); only the graph-builder API differs. That's the whole point of the
adapter — the workflow is portable, the engine is swappable.

LangGraph is an optional dependency. Install it with:  pip install "orchestrakit[langgraph]"
The import is deferred to `run()` so importing this module never requires langgraph.
"""

from __future__ import annotations

from typing import Any, TypedDict

from orchestrakit.engines.base import ResearchOutcome
from orchestrakit.engines.flow import ResearchFlow


class _ResearchState(TypedDict, total=False):
    topic: str
    assignments: list[tuple[str, str]]
    sections: list[tuple[str, str]]
    report: str
    revisions: int
    tokens: int


class LangGraphResearchEngine:
    """Wires the shared ResearchFlow steps into a real langgraph.StateGraph."""

    name = "langgraph"

    def __init__(self, **flow_kwargs: Any) -> None:
        self.flow = ResearchFlow(**flow_kwargs)

    def run(self, topic: str) -> ResearchOutcome:
        from langgraph.graph import END, StateGraph  # deferred: optional dependency

        g = StateGraph(_ResearchState)
        g.add_node("plan", self.flow.plan)
        g.add_node("research", self.flow.research)
        g.add_node("synthesize", self.flow.synthesize)
        g.set_entry_point("plan")
        g.add_edge("plan", "research")
        g.add_edge("research", "synthesize")
        g.add_conditional_edges(
            "synthesize", self.flow.quality_route, {"retry": "synthesize", "done": END}
        )

        final = g.compile().invoke({"topic": topic, "revisions": 0, "tokens": 0})
        return ResearchOutcome(
            topic=topic,
            report=final.get("report", ""),
            sections=final.get("sections", []),
            engine=self.name,
            revisions=final.get("revisions", 0),
            tokens=final.get("tokens", 0),
        )
