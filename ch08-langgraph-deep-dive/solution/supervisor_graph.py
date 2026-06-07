# OrchestraKit · Chapter 8 — LangGraph Deep Dive  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A **supervisor multi-agent system** on real LangGraph.

A supervisor agent receives a user query and routes it, one step at a time, to specialist worker
agents — a web researcher, a RAG agent, and an NL2SQL agent — looping until it has enough to
answer, then composing a final response::

    query → supervisor ⇄ {web_research | rag | nl2sql} → … → FINISH → compose → answer

OrchestraKit (``orchestrakit.multiagent``) supplies the agents and the supervisor router; this file
is the LangGraph wiring — the `StateGraph`, the reduced `findings` channel, the conditional edges
that make the supervisor loop, and the finish path.

Run the demo:  ``python -m supervisor_graph "which region has the highest revenue?"``
"""

from __future__ import annotations

# --- run directly via this chapter's .venv (so `python3 solution/foo.py` just works) -----------
# This chapter uses a real third-party framework that lives in its own .venv. When executed as a
# script we re-exec under that interpreter; if it isn't set up yet we say how. Importing this module
# (the tests do) leaves __name__ != "__main__", so none of this runs during testing.
if __name__ == "__main__":
    import os as _os
    import sys as _sys
    from pathlib import Path as _Path

    _chapter = next((p for p in _Path(__file__).resolve().parents if (p / "requirements.txt").exists()), None)
    if _chapter is not None:
        _vpy = _chapter / ".venv" / "bin" / "python"
        if not _vpy.exists():
            _vpy = _chapter / ".venv" / "Scripts" / "python.exe"  # Windows
        if _vpy.exists():
            if _Path(_sys.executable).resolve() != _vpy.resolve():
                _os.execv(str(_vpy), [str(_vpy), *_sys.argv])  # replace this process with the venv one
        else:
            _sys.exit(
                f"\n[{_chapter.name}] needs its environment first — it uses a real framework.\n"
                f"  Linux/macOS:  cd {_chapter}  &&  ./setup.sh\n"
                f"  Windows:      cd {_chapter}  ;  .\\setup.ps1\n"
                f"Then re-run:    python3 {_Path(__file__).parent.name}/{_Path(__file__).name}\n"
            )
# ----------------------------------------------------------------------------------------------

import operator
from typing import Annotated, Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver  # back-compat alias for InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

# --- make the shared OrchestraKit package importable when run directly (no install needed) ---
import sys as _sys
from pathlib import Path as _Path
_ork_root = next((p for p in _Path(__file__).resolve().parents if (p / "orchestrakit").is_dir()), None)
if _ork_root and str(_ork_root) not in _sys.path:
    _sys.path.insert(0, str(_ork_root))
# ----------------------------------------------------------------------------------------------

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.multiagent import (
    WORKERS,
    compose_answer,
    default_db,
    default_retriever,
    make_supervisor,
    nl2sql_agent,
    rag_agent,
    web_research_agent,
)


# region state
class AgentState(TypedDict, total=False):
    """Shared state for the supervisor graph. ``findings`` is a **reduced** channel
    (``Annotated[list, operator.add]``) so every worker's result is *appended* as the supervisor
    loops, instead of the latest worker overwriting the others."""

    query: str
    findings: Annotated[list[tuple[str, str]], operator.add]
    next: str
    answer: str
    steps: int
# endregion


# region build
def route_from_supervisor(state: AgentState) -> str:
    """The conditional-edge router: read the supervisor's decision out of the state."""
    return state.get("next", "FINISH")


def build_supervisor_graph(supervisor, web_research, rag, nl2sql, compose, *, checkpointer=None):
    """Wire the supervisor and its workers into a compiled LangGraph graph.

    Topology: the supervisor is the hub. A **conditional edge** routes from the supervisor to one
    worker (or to ``compose`` on FINISH); every worker routes **back** to the supervisor, forming
    the delegate-and-report loop. ``compose`` ends the run.

    Passing a ``checkpointer`` (e.g. ``MemorySaver``) makes the run **durable**: after every
    superstep LangGraph persists the state under the run's ``thread_id``, so the graph can be
    inspected mid-run, continued in a later turn, and — with a *durable* checkpointer
    (``SqliteSaver``/``PostgresSaver``, not the in-memory ``MemorySaver``) — resumed after a
    process crash. Note that resuming re-runs the *failed* node, so for transient failures we also
    attach a node-level ``RetryPolicy`` (below): checkpointing and retry are **orthogonal** —
    durability gets you back to the last good superstep; the retry policy gets a flaky node past a
    transient error. This is the deep-dive feature of the chapter.
    """
    graph = StateGraph(AgentState)

    graph.add_node("supervisor", supervisor)
    # web_research reaches an external system, so it gets a retry policy: on a transient failure
    # LangGraph re-invokes the node (up to max_attempts) instead of letting the run die and losing
    # the findings gathered so far. Retry is per-node and independent of the checkpointer.
    graph.add_node("web_research", web_research, retry_policy=RetryPolicy(max_attempts=3))
    graph.add_node("rag", rag)
    graph.add_node("nl2sql", nl2sql)
    graph.add_node("compose", compose)

    graph.add_edge(START, "supervisor")  # modern idiom; symmetric with add_edge("compose", END)
    graph.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {"web_research": "web_research", "rag": "rag", "nl2sql": "nl2sql", "FINISH": "compose"},
    )
    for worker in WORKERS:
        graph.add_edge(worker, "supervisor")
    graph.add_edge("compose", END)

    return graph.compile(checkpointer=checkpointer)
# endregion


# region run
def _build_default_app(
    supervisor_client: LLMClient | None,
    worker_client: LLMClient | None,
    sql_client: LLMClient | None,
    checkpointer=None,
):
    supervisor_client = supervisor_client or LLMClient(
        ScriptedProvider([*WORKERS, "FINISH"]), model="scripted")  # demo: visit each worker once
    worker_client = worker_client or LLMClient(EchoProvider(prefix="finding:"), model="echo")
    sql_client = sql_client or LLMClient(
        ScriptedProvider(["SELECT region FROM sales ORDER BY revenue DESC LIMIT 1"]), model="scripted")
    return build_supervisor_graph(
        make_supervisor(supervisor_client),
        web_research_agent(worker_client),
        rag_agent(default_retriever(), worker_client),
        nl2sql_agent(sql_client, default_db()),
        compose_answer(worker_client),
        checkpointer=checkpointer,
    )


def run_supervisor(
    query: str,
    *,
    supervisor_client: LLMClient | None = None,
    worker_client: LLMClient | None = None,
    sql_client: LLMClient | None = None,
    recursion_limit: int = 25,
) -> dict[str, Any]:
    """Build the agents (OrchestraKit) + the graph (LangGraph) and run one query to completion.

    Offline by default: the supervisor follows a fixed route and the workers use the echo/scripted
    providers, so this runs with no network and no API key. Inject your own clients for real models.
    """
    app = _build_default_app(supervisor_client, worker_client, sql_client)
    return app.invoke(
        {"query": query, "findings": [], "steps": 0},
        config={"recursion_limit": recursion_limit},
    )
# endregion


# region checkpoint
def run_supervisor_checkpointed(
    query: str,
    *,
    thread_id: str = "default",
    checkpointer: MemorySaver | None = None,
    recursion_limit: int = 25,
) -> tuple[dict[str, Any], MemorySaver]:
    """Run the supervisor with a durable checkpointer, keyed by ``thread_id``.

    Returns the final state AND the checkpointer, so a caller can later inspect or resume the run.
    The same ``thread_id`` addresses the same persisted conversation; a different one is a fresh run.
    """
    checkpointer = checkpointer or MemorySaver()
    app = _build_default_app(None, None, None, checkpointer=checkpointer)
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": recursion_limit}
    final = app.invoke({"query": query, "findings": [], "steps": 0}, config=config)
    return final, checkpointer


def load_checkpoint(checkpointer: MemorySaver, thread_id: str = "default") -> dict[str, Any]:
    """Read the persisted state for ``thread_id`` back out of the checkpointer — proof of durability.

    Rebuilds a graph bound to the same checkpointer and asks LangGraph for the saved state values.
    """
    app = _build_default_app(None, None, None, checkpointer=checkpointer)
    snapshot = app.get_state({"configurable": {"thread_id": thread_id}})
    return dict(snapshot.values)
# endregion


# region stream
def stream_supervisor(
    query: str,
    *,
    supervisor_client: LLMClient | None = None,
    worker_client: LLMClient | None = None,
    sql_client: LLMClient | None = None,
    recursion_limit: int = 25,
) -> list[tuple[str, dict[str, Any]]]:
    """Run the graph but **observe each superstep as it happens** via ``app.stream(...)``.

    Where ``invoke`` returns only the final state, ``stream(..., stream_mode="updates")`` yields one
    event per node that fired — the supervisor's routing decision, then each worker's finding — so an
    operator can log/trace the run live (the observability §8.8 prescribes). This is the cheap
    foundation for tracing and per-turn cost accounting: every event is a place to emit a span or add
    up tokens. We collect ``(node_name, partial_update)`` pairs here so the demo/tests can assert on
    the live decision stream; a real service would log or trace each event instead.
    """
    app = _build_default_app(supervisor_client, worker_client, sql_client)
    events: list[tuple[str, dict[str, Any]]] = []
    for update in app.stream(
        {"query": query, "findings": [], "steps": 0},
        config={"recursion_limit": recursion_limit},
        stream_mode="updates",
    ):
        for node_name, partial in update.items():
            events.append((node_name, partial))
    return events
# endregion


def main() -> None:  # pragma: no cover
    import sys

    query = " ".join(sys.argv[1:]) or "which region has the highest revenue, and how do agents work?"
    final = run_supervisor(query)
    print(f"Q: {query}\n")
    for agent, finding in final.get("findings", []):
        print(f"  [{agent}] {finding}")
    print(f"\nANSWER:\n{final.get('answer', '')}")


if __name__ == "__main__":
    main()
