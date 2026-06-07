# OrchestraKit · Chapter 7 — Swarm AI Architecture  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A **decentralized handoff swarm** on real LangGraph, with cycle detection and escalation.

Unlike a supervisor (Chapter 8), a swarm has no central router: each agent decides for itself
whether to *handle* the request or *hand off* to a better-suited peer. We build a support swarm —
triage, billing, technical — where a case bounces between agents until one resolves it::

    query → triage ──handoff──▶ billing ──handoff──▶ technical ──answer──▶ END
              ▲  └──────── any agent may hand off to any peer ────────┘
              └── cycle / no-fit / hop budget ──▶ escalate ──▶ END

Decentralized routing is powerful but fragile: agents can bounce a case forever, or hand it to a
peer who already saw it. A robust swarm therefore guards against **cycles** (a peer already in the
handoff trace) and **dead ends** (no peer fits), and **escalates** to a human when either happens or
the hop budget runs out. Routing lives *inside each agent* — what distinguishes a swarm from a
supervisor. OrchestraKit supplies the LLM client; this file is the LangGraph wiring.

    python solution/support_swarm.py "I was double charged on my invoice"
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

AGENTS: tuple[str, ...] = ("triage", "billing", "technical")
MAX_HOPS = 6  # backstop bound: escalate if the case is handed off too many times (the cycle
              # guard below fires first in a small swarm; the budget covers non-cyclic wandering)


# region state
class SwarmState(TypedDict, total=False):
    """``trace`` (the handoff path) is a **reduced** channel — each agent appends itself as the
    case is handed around, so it must concatenate rather than overwrite."""

    query: str
    trace: Annotated[list[str], operator.add]
    active: str        # the next agent to run, "escalate", or "DONE"
    answer: str
    steps: int
# endregion


# region agent
def make_agent(client: LLMClient, name: str, peers: list[str]) -> Callable[[dict], dict]:
    """A swarm agent: ANSWER the case, or HAND OFF to a peer — guarding against cycles and dead ends.

    The agent never trusts the handoff blindly: if the chosen peer has already handled the case
    (it is in ``trace`` — the **cycle guard**, the swarm's primary termination mechanism), if it
    names itself, if no named peer fits, or if the hop budget is spent (the backstop), it escalates."""

    def node(state: SwarmState) -> dict[str, Any]:
        decision = client.complete([
            Message.system(
                f"You are the {name} support agent. Your peers are: {', '.join(peers)}. "
                "If this request is in your area, reply 'ANSWER: <reply>'. Otherwise reply "
                "'HANDOFF: <peer>' naming the peer who should take it."),
            Message.user(state["query"]),
        ]).content.strip()

        trace = state.get("trace", [])
        steps = state.get("steps", 0) + 1
        update: dict[str, Any] = {"trace": [name], "steps": steps}

        if decision.upper().startswith("ANSWER:"):
            update["answer"] = decision.split(":", 1)[-1].strip()
            update["active"] = "DONE"
            return update

        target = next((p for p in peers if p in decision.lower()), None)
        # Cycle guard (``target in trace``) is the headline mechanism: it halts a back-and-forth
        # loop in at most |AGENTS| hops, long before the MAX_HOPS backstop can fire. ``target ==
        # name`` is redundant once this agent is in ``trace``, but catches a first-run self-handoff
        # a real LLM can emit (``trace`` here is the pre-append value, so ``name`` is not yet in it).
        if target is None or target == name or target in trace or steps >= MAX_HOPS:
            update["active"] = "escalate"   # dead end, self-handoff, cycle, or budget exhausted
        else:
            update["active"] = target
        return update

    return node


def escalate_node(state: SwarmState) -> dict[str, Any]:
    """Terminal node: a human takes over when the swarm cannot resolve the case itself."""
    return {"answer": f"Escalated to a human supervisor after {state.get('steps', 0)} hops.",
            "active": "DONE"}


def route_swarm(state: SwarmState) -> str:
    """The conditional-edge router: follow the active agent's decision (a peer, escalate, or DONE)."""
    return state.get("active", "DONE")
# endregion


# region build
def build_support_swarm(client: LLMClient, agents: tuple[str, ...] = AGENTS):
    """Wire a decentralized handoff swarm (with an escalation exit) into a compiled LangGraph graph.

    Every agent gets a conditional edge to *every* peer, to ``escalate``, and to END — so any agent
    can hand off to any other, with no central supervisor. ``triage`` is where a new case enters.
    """
    graph = StateGraph(SwarmState)
    for name in agents:
        peers = [p for p in agents if p != name]
        graph.add_node(name, make_agent(client, name, peers))
    graph.add_node("escalate", escalate_node)
    graph.set_entry_point("triage")
    routes = {peer: peer for peer in agents}
    routes["escalate"] = "escalate"
    routes["DONE"] = END
    for name in agents:
        graph.add_conditional_edges(name, route_swarm, routes)
    graph.add_edge("escalate", END)
    return graph.compile()
# endregion


# region run
def run_swarm(query: str, *, client: LLMClient | None = None) -> dict[str, Any]:
    from orchestrakit.core.providers.scripted import ScriptedProvider

    # offline default: triage hands the case to billing, which resolves it
    client = client or LLMClient(
        ScriptedProvider(["HANDOFF: billing", "ANSWER: Refunded the duplicate charge."]), model="scripted")
    app = build_support_swarm(client)
    # Each hop is ~2 LangGraph super-steps (the agent node + its routing edge), and recursion_limit
    # counts super-steps, not hops — so a MAX_HOPS budget needs ~2*MAX_HOPS+1 super-steps of head-room.
    return app.invoke({"query": query, "trace": [], "steps": 0},
                      config={"recursion_limit": 2 * MAX_HOPS + 1})
# endregion


def main() -> None:  # pragma: no cover
    import sys

    query = " ".join(sys.argv[1:]) or "I was double charged on my invoice"
    final = run_swarm(query)
    print(f"Q: {query}\n")
    print("handoff path:", " → ".join(final.get("trace", [])))
    print("answer:", final.get("answer", "(unresolved)"))


if __name__ == "__main__":
    main()
