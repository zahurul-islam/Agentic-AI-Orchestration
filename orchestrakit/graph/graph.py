# OrchestraKit · Chapter 8 — LangGraph Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A minimal stateful graph engine — what LangGraph is, in ~60 lines.

Before adopting LangGraph, it pays to understand what it actually does. Strip away the features and
a LangGraph `StateGraph` is this: a set of **nodes** (functions that read shared state and return a
*partial update*), wired by **edges** (always go A→B) and **conditional edges** (a router function
picks the next node from the current state). You compile it, then `invoke(state)`; the engine walks
the graph, merging each node's update into the state, until it reaches END.

That's the whole model. Conditional edges give you branching and **loops** (a node can route back to
an earlier node — that's how retries work), and a step budget keeps a loop from running forever
(the same `max_steps` discipline as our ReAct loop in Chapter 3).

We build this from scratch so the LangGraph adapter in `engines/langgraph_engine.py` is demystified:
you'll see it's the same graph, expressed in someone else's API.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

State = dict[str, Any]
NodeFn = Callable[[State], State | None]  # returns a partial state update (or None)
Router = Callable[[State], str]  # returns the next node name (or END)

START = "__start__"
END = "__end__"


class GraphError(RuntimeError):
    pass


class StateGraph:
    """Builder for a stateful graph. Mirrors LangGraph's surface: add_node / add_edge /
    add_conditional_edges / set_entry_point / compile."""

    def __init__(self) -> None:
        self._nodes: dict[str, NodeFn] = {}
        self._edges: dict[str, str] = {}
        self._cond: dict[str, tuple[Router, Mapping[str, str] | None]] = {}
        self._entry: str | None = None

    def add_node(self, name: str, fn: NodeFn) -> StateGraph:
        if name in (START, END):
            raise GraphError(f"{name!r} is reserved")
        self._nodes[name] = fn
        return self

    def add_edge(self, src: str, dst: str) -> StateGraph:
        self._edges[src] = dst
        return self

    def add_conditional_edges(
        self, src: str, router: Router, mapping: Mapping[str, str] | None = None
    ) -> StateGraph:
        """`router(state)` returns a key; `mapping` (optional) translates the key to a node name.
        Without a mapping, the key IS the next node name. Use END as a target to finish."""
        self._cond[src] = (router, mapping)
        return self

    def set_entry_point(self, name: str) -> StateGraph:
        self._entry = name
        return self

    def compile(self) -> CompiledGraph:
        if self._entry is None:
            raise GraphError("no entry point set")
        return CompiledGraph(self._nodes, self._edges, self._cond, self._entry)


class CompiledGraph:
    def __init__(self, nodes, edges, cond, entry) -> None:
        self._nodes = nodes
        self._edges = edges
        self._cond = cond
        self._entry = entry

    def _next(self, node: str, state: State) -> str:
        if node in self._cond:
            router, mapping = self._cond[node]
            key = router(state)
            return mapping.get(key, key) if mapping else key
        return self._edges.get(node, END)

    def invoke(self, state: State, *, max_steps: int = 50) -> State:
        """Run the graph from the entry node, merging each node's partial update into state."""
        node = self._entry
        steps = 0
        state = dict(state)  # never mutate the caller's dict
        while node != END:
            if node not in self._nodes:
                raise GraphError(f"unknown node {node!r}")
            if steps >= max_steps:
                raise GraphError(f"graph exceeded max_steps={max_steps} (infinite loop?)")
            steps += 1
            update = self._nodes[node](state) or {}
            state = {**state, **update}  # immutable merge, per our coding rules
            node = self._next(node, state)
        return state
