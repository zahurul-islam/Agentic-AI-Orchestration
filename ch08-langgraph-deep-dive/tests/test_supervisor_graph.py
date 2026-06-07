# OrchestraKit · Chapter 8 — LangGraph Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 8 — the supervisor multi-agent graph.

Runs against the module selected by ``conftest.py`` (your ``starter/`` by default,
the reference ``solution/`` when ``ORK_TARGET=solution``). Requires **real LangGraph**:

    pip install -e ".[langgraph,dev]"

Deterministic and offline: the supervisor's routing is driven by a ScriptedProvider and the
workers use OrchestraKit's offline providers + a stub search + an in-memory SQLite DB — no network,
no API key — yet the graph is the genuine ``langgraph`` runtime.
"""

from __future__ import annotations

import operator
import typing

from supervisor_graph import (
    AgentState, build_supervisor_graph, load_checkpoint, run_supervisor,
    run_supervisor_checkpointed, stream_supervisor)

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.multiagent import (
    compose_answer,
    default_db,
    default_retriever,
    is_readonly_select,
    make_supervisor,
    nl2sql_agent,
    rag_agent,
    web_research_agent,
)


def _supervisor(*decisions: str) -> LLMClient:
    """A supervisor whose routing decisions are fixed (deterministic test double)."""
    return LLMClient(ScriptedProvider(list(decisions)), model="scripted")


def test_supervisor_routes_through_all_workers_then_finishes():
    final = run_supervisor("anything", supervisor_client=_supervisor("web_research", "rag", "nl2sql", "FINISH"))
    agents = [agent for agent, _ in final["findings"]]
    assert agents == ["web_research", "rag", "nl2sql"]   # each specialist ran, in order
    assert final["steps"] == 4                            # four supervisor turns incl. FINISH
    assert final["answer"].strip()                        # compose produced a final answer


def test_supervisor_can_finish_early():
    final = run_supervisor("a quick one", supervisor_client=_supervisor("rag", "FINISH"))
    assert [agent for agent, _ in final["findings"]] == ["rag"]
    assert final["answer"].strip()


def test_findings_is_an_add_reduced_channel():
    """Core LangGraph idea: each worker APPENDS to ``findings`` as the supervisor loops, so the
    channel must carry the ``operator.add`` reducer (not last-write-wins)."""
    hints = typing.get_type_hints(AgentState, include_extras=True)
    ann = hints["findings"]
    assert operator.add in getattr(ann, "__metadata__", ()), (
        "findings must be Annotated[list, operator.add] so workers' results accumulate"
    )


def test_nl2sql_worker_runs_real_sql():
    sql = _supervisor("SELECT region FROM sales ORDER BY revenue DESC LIMIT 1")  # one scripted query
    final = run_supervisor("top region by revenue", supervisor_client=_supervisor("nl2sql", "FINISH"), sql_client=sql)
    nl2sql_finding = next(text for agent, text in final["findings"] if agent == "nl2sql")
    assert "east" in nl2sql_finding   # east=140 is the max in the demo DB → real query executed


def test_checkpointer_persists_state_for_a_thread():
    """The deep-dive feature: with a checkpointer, the run's final state is durably saved under its
    thread id and can be read back — the basis of resuming a crashed or paused run."""
    final, saver = run_supervisor_checkpointed("durable query", thread_id="t1")
    assert final["answer"].strip()
    saved = load_checkpoint(saver, "t1")           # read the persisted state back out
    # the checkpoint round-trips tuples as lists, so compare normalized (agent, text) pairs
    norm = lambda fs: [tuple(f) for f in fs]
    assert norm(saved["findings"]) == norm(final["findings"])   # state survived in the checkpoint
    assert saved["answer"] == final["answer"]


def test_distinct_threads_are_isolated_in_the_checkpointer():
    _final, saver = run_supervisor_checkpointed("query A", thread_id="alpha")
    # a thread that was never run has no saved findings
    assert load_checkpoint(saver, "never-run").get("findings", []) == []


def test_nl2sql_refuses_non_select_sql():
    """M1 guardrail: the model's SQL is untrusted, so a non-SELECT (here a DROP) must be rejected
    instead of executed verbatim."""
    assert is_readonly_select("SELECT region FROM sales") is True
    assert is_readonly_select("DROP TABLE sales") is False
    assert is_readonly_select("SELECT 1; DROP TABLE sales") is False  # multi-statement smuggling
    malicious = _supervisor("DROP TABLE sales")
    final = run_supervisor("delete everything",
                           supervisor_client=_supervisor("nl2sql", "FINISH"), sql_client=malicious)
    finding = next(text for agent, text in final["findings"] if agent == "nl2sql")
    assert "refused" in finding   # the worker refused rather than running the destructive SQL


def test_stream_emits_each_supervisor_decision_and_finding():
    """M3 observability: streaming yields one event per superstep so a run can be traced live."""
    events = stream_supervisor("anything",
                               supervisor_client=_supervisor("web_research", "rag", "nl2sql", "FINISH"))
    nodes = [name for name, _ in events]
    assert nodes[0] == "supervisor"                      # first event is the routing decision
    assert {"web_research", "rag", "nl2sql", "compose"} <= set(nodes)  # workers + compose streamed


def test_graph_has_supervisor_and_three_workers():
    echo = LLMClient(EchoProvider(), model="echo")
    sql = LLMClient(ScriptedProvider(["SELECT 1"]), model="scripted")
    app = build_supervisor_graph(
        make_supervisor(echo),
        web_research_agent(echo),
        rag_agent(default_retriever(), echo),
        nl2sql_agent(sql, default_db()),
        compose_answer(echo),
    )
    names = set(app.get_graph().nodes)
    assert {"supervisor", "web_research", "rag", "nl2sql", "compose"} <= names
