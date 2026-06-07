# OrchestraKit · Chapter 8 — LangGraph Deep Dive  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Build a **supervisor multi-agent system** on real LangGraph — your turn.

A supervisor agent routes a user query to specialist workers (web research, RAG, NL2SQL),
looping until it can answer, then composes a final response::

    query → supervisor ⇄ {web_research | rag | nl2sql} → … → FINISH → compose → answer

OrchestraKit gives you the agents and the supervisor router (``orchestrakit.multiagent``); your
job is the LangGraph wiring. Work through the TODOs top-to-bottom, then run the tests:

    cd learn && source .venv/bin/activate
    pip install -e ".[langgraph,dev]"
    pytest ch08-langgraph-deep-dive/tests        # red until the TODOs are done

Stuck? The complete version is in ``../solution/supervisor_graph.py``.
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

import operator  # noqa: F401  (for the findings reducer)
from typing import Annotated, Any, TypedDict  # noqa: F401

from langgraph.checkpoint.memory import MemorySaver  # back-compat alias for InMemorySaver
from langgraph.graph import END, START, StateGraph  # noqa: F401  (START used in TODO 3c)
from langgraph.types import RetryPolicy  # noqa: F401  (for the web_research retry in TODO 3b)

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


# ── TODO 1 · The shared state ──────────────────────────────────────────────────────────────
# Every node reads and writes this state. The key idea is ``findings``: as the supervisor loops,
# EACH worker appends its result, so the channel must MERGE writes (list concat), not overwrite.
# Express that with a reducer:  Annotated[list[tuple[str, str]], operator.add].
class AgentState(TypedDict, total=False):
    query: str
    # TODO 1: make `findings` a reduced channel so each worker's result is appended
    findings: list[tuple[str, str]]   # <-- replace with Annotated[list[tuple[str, str]], operator.add]
    next: str        # the supervisor's routing decision: a worker name, or "FINISH"
    answer: str
    steps: int


# ── TODO 2 · The conditional-edge router ─────────────────────────────────────────────────────
def route_from_supervisor(state: AgentState) -> str:
    """Return where to go next, read from the supervisor's decision in the state."""
    # TODO 2: return state["next"] (default to "FINISH" if missing)
    raise NotImplementedError("route_from_supervisor: return the supervisor's next-hop")


# ── TODO 3 · Build the supervisor graph ──────────────────────────────────────────────────────
def build_supervisor_graph(supervisor, web_research, rag, nl2sql, compose, *, checkpointer=None):
    """Wire the supervisor + workers into a compiled LangGraph graph and return it.

    Steps:
      a) ``graph = StateGraph(AgentState)``
      b) add five nodes: "supervisor", "web_research", "rag", "nl2sql", "compose"
         (bound to the matching argument). ``web_research`` reaches an external system, so give it a
         retry: ``add_node("web_research", web_research, retry_policy=RetryPolicy(max_attempts=3))``.
         (Retry is per-node and ORTHOGONAL to the checkpointer — see TODO 5.)
      c) ``graph.add_edge(START, "supervisor")`` (modern idiom; symmetric with the compose→END edge)
      d) add a CONDITIONAL edge from "supervisor" using ``route_from_supervisor``, mapping
         {"web_research": "web_research", "rag": "rag", "nl2sql": "nl2sql", "FINISH": "compose"}
      e) add an edge from EACH worker in ``WORKERS`` back to "supervisor" (the report-back loop)
      f) add edge "compose" → END, then ``return graph.compile(checkpointer=checkpointer)``
         (passing the checkpointer makes the run DURABLE — see TODO 5)
    """
    graph = StateGraph(AgentState)
    # TODO 3a-3f
    raise NotImplementedError("build_supervisor_graph: wire the supervisor StateGraph")


# ── TODO 4 · Run a query end-to-end ──────────────────────────────────────────────────────────
def run_supervisor(
    query: str,
    *,
    supervisor_client: LLMClient | None = None,
    worker_client: LLMClient | None = None,
    sql_client: LLMClient | None = None,
    recursion_limit: int = 25,
) -> dict[str, Any]:
    """Construct the agents (OrchestraKit) and the graph (your `build_supervisor_graph`), then run.

    Defaults make it offline: a scripted supervisor visits each worker once, workers echo, NL2SQL
    runs a scripted query. Build the agents like this, then invoke the compiled graph:

        supervisor = make_supervisor(supervisor_client)
        web        = web_research_agent(worker_client)
        rag_node   = rag_agent(default_retriever(), worker_client)
        sql_node   = nl2sql_agent(sql_client, default_db())
        compose    = compose_answer(worker_client)
        app = build_supervisor_graph(supervisor, web, rag_node, sql_node, compose)
        return app.invoke({"query": query, "findings": [], "steps": 0},
                          config={"recursion_limit": recursion_limit})
    """
    supervisor_client = supervisor_client or LLMClient(
        ScriptedProvider([*WORKERS, "FINISH"]), model="scripted")
    worker_client = worker_client or LLMClient(EchoProvider(prefix="finding:"), model="echo")
    sql_client = sql_client or LLMClient(
        ScriptedProvider(["SELECT region FROM sales ORDER BY revenue DESC LIMIT 1"]), model="scripted")

    # TODO 4: build the agents (above), build the graph, and invoke it with the recursion_limit
    raise NotImplementedError("run_supervisor: build the agents + graph and invoke")


# ── TODO 5 · Make the run durable with a checkpointer ────────────────────────────────────────
# The deep-dive feature: a checkpointer persists state after every superstep, keyed by a thread_id,
# so a run can be inspected mid-flight, continued in a later turn, and — with a *durable* backend
# (SqliteSaver/PostgresSaver, not the in-memory MemorySaver) — resumed after a crash. Resuming
# re-runs the failed node, so checkpointing is ORTHOGONAL to the per-node RetryPolicy (TODO 3b):
# durability returns you to the last good superstep; retry gets a flaky node past a transient error.
def _build_default_app(supervisor_client, worker_client, sql_client, checkpointer=None):
    """Helper: build the offline-default agents + graph (optionally with a checkpointer)."""
    supervisor_client = supervisor_client or LLMClient(
        ScriptedProvider([*WORKERS, "FINISH"]), model="scripted")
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


def run_supervisor_checkpointed(query, *, thread_id="default", checkpointer=None, recursion_limit=25):
    """TODO 5a — run the supervisor with a durable checkpointer keyed by `thread_id`.

      • ``checkpointer = checkpointer or MemorySaver()``
      • ``app = _build_default_app(None, None, None, checkpointer=checkpointer)``
      • ``config = {"configurable": {"thread_id": thread_id}, "recursion_limit": recursion_limit}``
      • ``final = app.invoke({"query": query, "findings": [], "steps": 0}, config=config)``
      • return ``(final, checkpointer)``
    """
    raise NotImplementedError("TODO 5a — run with a MemorySaver checkpointer + thread_id")


def load_checkpoint(checkpointer, thread_id="default"):
    """TODO 5b — read the persisted state for `thread_id` back out of the checkpointer.

      • ``app = _build_default_app(None, None, None, checkpointer=checkpointer)``
      • ``snapshot = app.get_state({"configurable": {"thread_id": thread_id}})``
      • return ``dict(snapshot.values)``
    """
    raise NotImplementedError("TODO 5b — return the saved state values for the thread")


# ── TODO 6 · Observe the run by STREAMING each superstep ──────────────────────────────────────
# `invoke` returns only the final state; `stream(..., stream_mode="updates")` yields one event per
# node that fires, so you can log/trace the supervisor's decisions and findings live. This is the
# observability hook §8.8 prescribes and the cheap foundation for tracing + per-turn cost accounting.
def stream_supervisor(query, *, supervisor_client=None, worker_client=None, sql_client=None,
                      recursion_limit=25):
    """TODO 6 — stream the run and collect ``(node_name, partial_update)`` per superstep.

      • ``app = _build_default_app(supervisor_client, worker_client, sql_client)``
      • iterate ``app.stream({"query": query, "findings": [], "steps": 0},
                            config={"recursion_limit": recursion_limit}, stream_mode="updates")``
      • each ``update`` is ``{node_name: partial_state}``; append ``(node_name, partial)`` to a list
      • return the list of events
    """
    raise NotImplementedError("TODO 6 — stream the graph and collect per-node update events")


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
