# OrchestraKit · Chapter 6 — Multi-Agent Systems Fundamentals  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A **parallel multi-agent team** on real LangGraph.

This is the multi-agent *fundamentals* chapter: decompose a task across specialists that run **in
parallel**, then **aggregate** their findings. No supervisor routes one agent at a time (Chapter 8)
and no peer hands off to another (Chapter 7) — just fan-out and fan-in, the simplest and most
common multi-agent shape::

              ┌─▶ overview ─┐
    dispatch ─┼─▶ risks   ──┼─▶ aggregate ─▶ report
              └─▶ outlook ──┘
        (analysts run concurrently; all write the reduced `results` channel)

The team is **data-driven**: pass any list of `(role, angle)` pairs and the graph fans out to that
many analysts. The reduced `results` channel is what makes the fan-in safe — every analyst writes
the same key in the same LangGraph superstep, and the ``operator.add`` reducer merges them without a
race. OrchestraKit supplies the LLM client; this file is the LangGraph wiring.

    python solution/research_team.py "the economics of fusion power"
"""

from __future__ import annotations

# --- run directly via this chapter's .venv (so `python3 solution/foo.py` just works) -----------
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
                _os.execv(str(_vpy), [str(_vpy), *_sys.argv])
        else:
            _sys.exit(
                f"\n[{_chapter.name}] needs its environment first — it uses a real framework.\n"
                f"  Linux/macOS:  cd {_chapter}  &&  ./setup.sh\n"
                f"  Windows:      cd {_chapter}  ;  .\\setup.ps1\n"
                f"Then re-run:    python3 {_Path(__file__).parent.name}/{_Path(__file__).name}\n"
            )
# ----------------------------------------------------------------------------------------------

import operator
from collections.abc import Callable
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, StateGraph

# --- make the shared OrchestraKit package importable when run directly (no install needed) ---
import sys as _sys
from pathlib import Path as _Path
_ork_root = next((p for p in _Path(__file__).resolve().parents if (p / "orchestrakit").is_dir()), None)
if _ork_root and str(_ork_root) not in _sys.path:
    _sys.path.insert(0, str(_ork_root))
# ----------------------------------------------------------------------------------------------

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.message import Message

# The team: a fixed set of analyst specialists, each owning one angle on the topic. Pass your own
# list to `build_research_team` to scale the team up or down — the graph adapts to its length.
ANGLES: list[tuple[str, str]] = [
    ("overview", "key facts, definitions, and the current state of the art"),
    ("risks", "challenges, risks, and open problems"),
    ("outlook", "near-term outlook and likely developments"),
]


# region state
class TeamState(TypedDict, total=False):
    """``results`` is a **reduced** channel (``Annotated[list, operator.add]``) so that the analysts,
    which run in parallel and all write `results`, are merged instead of racing to overwrite."""

    topic: str
    results: Annotated[list[tuple[str, str]], operator.add]
    report: str
# endregion


# region nodes
def make_analyst(client: LLMClient, role: str, angle: str) -> Callable[[dict], dict]:
    """One specialist node: study the topic from its assigned angle and write ONE result tuple.

    Returning ``{"results": [(role, finding)]}`` (a one-element list) is what lets the reducer
    merge every analyst's contribution — each node appends, none overwrites."""

    def node(state: TeamState) -> dict[str, Any]:
        finding = client.complete([
            Message.system(f"You are the '{role}' analyst. In 2–3 concise bullets, cover: {angle}."),
            Message.user(state["topic"]),
        ]).content
        return {"results": [(role, finding)]}

    return node


def make_aggregator(client: LLMClient) -> Callable[[dict], dict]:
    """The fan-in node: synthesize all analysts' findings into one structured report.

    Sorting by role gives a STABLE section order regardless of the non-deterministic order in which
    the parallel analysts happened to finish — a small but real multi-agent correctness concern."""

    def node(state: TeamState) -> dict[str, Any]:
        body = "\n\n".join(f"## {role}\n{finding}" for role, finding in sorted(state["results"]))
        report = client.complete([
            Message.system("Combine the analysts' findings into one short, structured report."),
            Message.user(f"TOPIC: {state['topic']}\n\nFINDINGS:\n{body}"),
        ]).content
        return {"report": report}

    return node
# endregion


# region build
def build_research_team(client: LLMClient, angles: list[tuple[str, str]] = ANGLES):
    """Wire a parallel fan-out / fan-in team into a compiled LangGraph graph.

    ``dispatch`` is the entry; an edge to each analyst makes them run **in parallel**; every analyst
    edges into ``aggregate``, which LangGraph runs only after all analysts complete (fan-in). The
    team size is whatever ``angles`` contains — the wiring is a loop, not a hardcoded set.
    """
    graph = StateGraph(TeamState)
    graph.add_node("dispatch", lambda state: {})        # entry; pure fan-out point
    graph.add_node("aggregate", make_aggregator(client))
    graph.set_entry_point("dispatch")
    for role, angle in angles:
        graph.add_node(role, make_analyst(client, role, angle))
        graph.add_edge("dispatch", role)                # fan-out: all analysts run concurrently
        graph.add_edge(role, "aggregate")               # fan-in: each reports into the aggregator
    graph.add_edge("aggregate", END)
    return graph.compile()
# endregion


# region run
def run_team(topic: str, *, client: LLMClient | None = None,
             angles: list[tuple[str, str]] = ANGLES) -> dict[str, Any]:
    from orchestrakit.core.providers.echo import EchoProvider

    client = client or LLMClient(EchoProvider(prefix="finding:"), model="echo")
    app = build_research_team(client, angles)
    return app.invoke({"topic": topic, "results": []})
# endregion


def main() -> None:  # pragma: no cover
    import sys

    topic = " ".join(sys.argv[1:]) or "the economics of fusion power"
    final = run_team(topic)
    print(f"TOPIC: {topic}\n")
    for role, finding in sorted(final.get("results", [])):
        print(f"  [{role}] {finding}")
    print(f"\nREPORT:\n{final.get('report', '')}")


if __name__ == "__main__":
    main()
