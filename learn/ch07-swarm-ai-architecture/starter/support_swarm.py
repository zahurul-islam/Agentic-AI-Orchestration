# OrchestraKit · Chapter 7 — Swarm AI Architecture  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Build a **decentralized handoff swarm** on real LangGraph — your turn.

No central router: each agent decides for itself to ANSWER the case or HAND OFF to a peer. The
catch is robustness — a swarm can bounce a case forever or hand it to a peer who already saw it. So
your agents guard against **cycles** (a peer already in the trace) and **dead ends** (no peer fits),
and **escalate** to a human when either happens or the hop budget runs out::

    query → triage ──handoff──▶ billing ──answer──▶ END
              └── cycle / no-fit / hop budget ──▶ escalate ──▶ END

WHAT IS ALREADY DONE FOR YOU:
  • `AGENTS`, `MAX_HOPS`, `SwarmState` (with the reduced `trace` channel), `run_swarm`.
  • The `LLMClient` + offline `ScriptedProvider`.

WHAT YOU IMPLEMENT (TODO 1–4):
  1. `make_agent`         — the swarm agent: ANSWER, or HAND OFF (escalate on cycle / dead end / budget).
  2. `escalate_node`      — the terminal "hand to a human" node.
  3. `route_swarm`        — the conditional-edge router (returns the active target).
  4. `build_support_swarm`— wire every agent → every peer, → escalate, → END.

    cd learn/ch07-swarm-ai-architecture && ./setup.sh && source .venv/bin/activate
    pytest tests        # red until the four TODOs are done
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
MAX_HOPS = 6  # backstop bound; the cycle guard (a peer already in trace) is the primary halt


class SwarmState(TypedDict, total=False):
    query: str
    trace: Annotated[list[str], operator.add]   # reduced: each agent appends itself
    active: str                                  # next agent, "escalate", or "DONE"
    answer: str
    steps: int


def make_agent(client: LLMClient, name: str, peers: list[str]) -> Callable[[dict], dict]:
    """TODO 1 — a swarm agent that answers or hands off, guarding against cycles / dead ends.

    In the node:
      • Ask the model (system prompt names this agent's peers); read ``decision`` (stripped).
      • ``trace = state.get("trace", [])``;  ``steps = state.get("steps", 0) + 1``.
      • Start ``update = {"trace": [name], "steps": steps}``.
      • If decision starts with "ANSWER:": set ``update["answer"]`` (text after the colon) and
        ``update["active"] = "DONE"``.
      • Else find ``target = next((p for p in peers if p in decision.lower()), None)`` and:
          - if ``target is None`` (no fit) OR ``target == name`` (self-handoff) OR
            ``target in trace`` (cycle — the primary halt) OR ``steps >= MAX_HOPS`` (backstop)
            → ``update["active"] = "escalate"``
          - else ``update["active"] = target``
      • return update
    """
    def node(state: SwarmState) -> dict[str, Any]:
        raise NotImplementedError("TODO 1 — answer or hand off; escalate on cycle / dead end / budget")
    return node


def escalate_node(state: SwarmState) -> dict[str, Any]:
    """TODO 2 — the terminal escalation node.

    Return ``{"answer": f"Escalated to a human supervisor after {state.get('steps', 0)} hops.",
              "active": "DONE"}``.
    """
    raise NotImplementedError("TODO 2 — hand the case to a human")


def route_swarm(state: SwarmState) -> str:
    """TODO 3 — return the active target so the conditional edge can follow it.

    Return ``state.get("active", "DONE")``.
    """
    raise NotImplementedError("TODO 3 — return the active routing key")


def build_support_swarm(client: LLMClient, agents: tuple[str, ...] = AGENTS):
    """TODO 4 — wire the swarm: every agent → every peer, → escalate, → END.

      • ``graph = StateGraph(SwarmState)``
      • for each name in agents: ``peers = [p for p in agents if p != name]``; add node
        ``make_agent(client, name, peers)``.
      • add node "escalate" = `escalate_node`;  ``graph.set_entry_point("triage")``.
      • ``routes = {peer: peer for peer in agents}``; ``routes["escalate"] = "escalate"``;
        ``routes["DONE"] = END``.
      • for each name in agents: ``graph.add_conditional_edges(name, route_swarm, routes)``.
      • ``graph.add_edge("escalate", END)`` and ``return graph.compile()``.
    """
    raise NotImplementedError("TODO 4 — wire the decentralized swarm with an escalation exit")


def run_swarm(query: str, *, client: LLMClient | None = None) -> dict[str, Any]:
    from orchestrakit.core.providers.scripted import ScriptedProvider

    client = client or LLMClient(
        ScriptedProvider(["HANDOFF: billing", "ANSWER: Refunded the duplicate charge."]), model="scripted")
    app = build_support_swarm(client)
    # Each hop is ~2 LangGraph super-steps (agent node + routing edge); recursion_limit counts
    # super-steps, not hops — so a MAX_HOPS budget needs ~2*MAX_HOPS+1 super-steps of head-room.
    return app.invoke({"query": query, "trace": [], "steps": 0},
                      config={"recursion_limit": 2 * MAX_HOPS + 1})


def main() -> None:  # pragma: no cover
    import sys

    query = " ".join(sys.argv[1:]) or "I was double charged on my invoice"
    final = run_swarm(query)
    print(f"Q: {query}\n")
    print("handoff path:", " → ".join(final.get("trace", [])))
    print("answer:", final.get("answer", "(unresolved)"))


if __name__ == "__main__":
    main()
