# OrchestraKit · Chapter 6 — Multi-Agent Systems Fundamentals  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Build a **parallel multi-agent team** on real LangGraph — your turn.

Decompose a task across specialists that run **in parallel**, then **aggregate** their findings —
the fan-out / fan-in shape, the simplest multi-agent system::

              ┌─▶ overview ─┐
    dispatch ─┼─▶ risks   ──┼─▶ aggregate ─▶ report
              └─▶ outlook ──┘

The team is data-driven: `build_research_team` fans out to however many `(role, angle)` pairs it is
given. The catch is the shared `results` channel — all analysts write it in the same superstep, so
it MUST be a *reduced* channel or the writes race.

WHAT IS ALREADY DONE FOR YOU:
  • `ANGLES` (the default specialist roster) and `run_team` (drives the compiled graph).
  • The `LLMClient` + offline `EchoProvider`, so everything is deterministic.

WHAT YOU IMPLEMENT (TODO 1–4):
  1. `TeamState.results`     — a reduced channel: ``Annotated[list[tuple[str, str]], operator.add]``.
  2. `make_analyst`          — a specialist node that writes ONE ``{"results": [(role, finding)]}``.
  3. `make_aggregator`       — the fan-in node: synthesize all findings (sort by role for stability).
  4. `build_research_team`   — wire dispatch → (each analyst in parallel) → aggregate → END.

    cd learn/ch06-multi-agent-systems-fundamentals && ./setup.sh && source .venv/bin/activate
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

ANGLES: list[tuple[str, str]] = [
    ("overview", "key facts, definitions, and the current state of the art"),
    ("risks", "challenges, risks, and open problems"),
    ("outlook", "near-term outlook and likely developments"),
]


class TeamState(TypedDict, total=False):
    topic: str
    # TODO 1: make `results` a REDUCED channel so parallel analysts merge instead of overwrite:
    #         results: Annotated[list[tuple[str, str]], operator.add]
    results: list[tuple[str, str]]
    report: str


def make_analyst(client: LLMClient, role: str, angle: str) -> Callable[[dict], dict]:
    """TODO 2 — a specialist node. Ask the model to cover `angle`, return ONE result tuple.

      • Build messages: a system prompt ``f"You are the '{role}' analyst. In 2–3 concise bullets,
        cover: {angle}."`` and a user message of ``state["topic"]``.
      • ``finding = client.complete([...]).content``
      • return ``{"results": [(role, finding)]}``  (a ONE-element list so the reducer can merge it)
    """
    def node(state: TeamState) -> dict[str, Any]:
        raise NotImplementedError("TODO 2 — analyst node: produce {'results': [(role, finding)]}")
    return node


def make_aggregator(client: LLMClient) -> Callable[[dict], dict]:
    """TODO 3 — the fan-in node: synthesize all findings into one report.

      • Build a body from ``sorted(state["results"])`` (sort by role for a STABLE section order):
        ``"\\n\\n".join(f"## {role}\\n{finding}" for role, finding in sorted(state["results"]))``
      • Ask the model to combine them, and return ``{"report": <content>}``.
    """
    def node(state: TeamState) -> dict[str, Any]:
        raise NotImplementedError("TODO 3 — aggregator node: synthesize {'report': ...}")
    return node


def build_research_team(client: LLMClient, angles: list[tuple[str, str]] = ANGLES):
    """TODO 4 — wire the parallel fan-out / fan-in team.

      • ``graph = StateGraph(TeamState)``
      • add node "dispatch" = ``lambda state: {}`` (entry / fan-out point), and "aggregate" = make_aggregator(client)
      • ``graph.set_entry_point("dispatch")``
      • for each (role, angle) in angles: add the analyst node, edge "dispatch"→role (fan-out),
        edge role→"aggregate" (fan-in)
      • ``graph.add_edge("aggregate", END)`` and ``return graph.compile()``
    """
    raise NotImplementedError("TODO 4 — wire the parallel fan-out / fan-in team")


def run_team(topic: str, *, client: LLMClient | None = None,
             angles: list[tuple[str, str]] = ANGLES) -> dict[str, Any]:
    from orchestrakit.core.providers.echo import EchoProvider

    client = client or LLMClient(EchoProvider(prefix="finding:"), model="echo")
    app = build_research_team(client, angles)
    return app.invoke({"topic": topic, "results": []})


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
