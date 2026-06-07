# OrchestraKit · Chapter 8 — LangGraph Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Research-to-Report on OrchestraKit's own from-scratch StateGraph."""

from __future__ import annotations

from orchestrakit.engines.base import ResearchOutcome
from orchestrakit.engines.flow import ResearchFlow
from orchestrakit.graph import END, StateGraph


class NativeGraphResearchEngine:
    """Wires the shared ResearchFlow steps into our minimal StateGraph (Chapter 8 §8.1)."""

    name = "native_graph"

    def __init__(self, **flow_kwargs) -> None:
        self.flow = ResearchFlow(**flow_kwargs)

    def _build(self) -> StateGraph:
        g = StateGraph()
        g.add_node("plan", self.flow.plan)
        g.add_node("research", self.flow.research)
        g.add_node("synthesize", self.flow.synthesize)
        g.set_entry_point("plan")
        g.add_edge("plan", "research")
        g.add_edge("research", "synthesize")
        # Conditional edge: loop synthesis once if the report is too thin, else finish.
        g.add_conditional_edges(
            "synthesize", self.flow.quality_route, {"retry": "synthesize", "done": END}
        )
        return g

    def run(self, topic: str) -> ResearchOutcome:
        final = self._build().compile().invoke({"topic": topic, "revisions": 0, "tokens": 0})
        return ResearchOutcome(
            topic=topic,
            report=final.get("report", ""),
            sections=final.get("sections", []),
            engine=self.name,
            revisions=final.get("revisions", 0),
            tokens=final.get("tokens", 0),
        )
