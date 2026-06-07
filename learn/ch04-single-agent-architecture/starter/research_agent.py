# OrchestraKit · Chapter 4 — Single-Agent Architecture  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Build a **stateful, multi-tool single agent** on real LangGraph — your turn.

The agent decides among SEARCH, CALC, or ANSWER each turn; its decision **routes** to one of two
tool nodes, whose results accumulate in the state's working memory, bounded by a step budget.

    query → agent ──(SEARCH)──▶ search ─┐
                  ──(CALC)────▶ calc  ──┤──▶ agent ──(ANSWER | budget)──▶ END

WHAT IS ALREADY DONE FOR YOU:
  • `ResearchAgentState` (with the `observations` reducer) and `make_agent` (the policy node).
  • `make_search` (the search tool node) and the safe `_safe_eval` arithmetic helper.
  • `run_agent` (drives the compiled graph with a ScriptedProvider).

WHAT YOU IMPLEMENT (TODO 1–3):
  1. `route_agent`           — the multi-way router: "search" / "calc" / "end" (budget-bounded).
  2. `make_calc`             — the calculator tool node (use `_safe_eval`).
  3. `build_research_agent`  — wire the agent + both tools into a compiled LangGraph loop.

    cd learn/ch04-single-agent-architecture && ./setup.sh && source .venv/bin/activate
    ORK_TARGET=starter pytest tests   # tests THIS starter — red until the three TODOs are done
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

import ast
import operator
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
from orchestrakit.search import offline_search

MAX_STEPS = 5


class ResearchAgentState(TypedDict, total=False):
    query: str
    observations: Annotated[list[str], operator.add]   # working memory: appended, not overwritten
    action: str
    summary: str
    steps: int


def make_agent(client: LLMClient):
    """The agent node (given): choose SEARCH / CALC / ANSWER from the query + observations."""

    def agent(state: ResearchAgentState) -> dict[str, Any]:
        seen = "\n".join(state.get("observations", [])) or "(none yet)"
        decision = client.complete([
            Message.system(
                "You are a research agent. Reply with EXACTLY ONE of:\n"
                "  'SEARCH: <query>'  to look something up,\n"
                "  'CALC: <expression>'  to do arithmetic,\n"
                "  'ANSWER: <summary>'  once you can answer.\n"
                "Use the observations you already have."),
            Message.user(f"QUESTION: {state['query']}\n\nOBSERVATIONS:\n{seen}"),
        ]).content.strip()
        update: dict[str, Any] = {"action": decision, "steps": state.get("steps", 0) + 1}
        if decision.upper().startswith("ANSWER:"):
            update["summary"] = decision.split(":", 1)[1].strip()
        return update

    return agent


def route_agent(state: ResearchAgentState) -> str:
    """TODO 1 — the multi-way router.

      • If ``state["steps"] >= MAX_STEPS`` → return "end" (budget exhausted).
      • Else look at the verb before the colon in ``state["action"]`` (upper-cased):
          "SEARCH" → "search",  "CALC" → "calc",  anything else (incl. "ANSWER") → "end".
    """
    raise NotImplementedError("TODO 1 — route to 'search' / 'calc' / 'end'")


def make_search(search=offline_search):
    """Search tool node (given): run the query and append the result to working memory."""

    def search_node(state: ResearchAgentState) -> dict[str, Any]:
        query = state["action"].split(":", 1)[1].strip()
        hits = search(query, 3)
        return {"observations": [f"results for '{query}': " + " | ".join(hits)]}

    return search_node


_ARITH = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
          ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
          ast.USub: operator.neg, ast.UAdd: operator.pos}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ARITH:
        return _ARITH[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ARITH:
        return _ARITH[type(node.op)](_safe_eval(node.operand))
    raise ValueError("unsupported expression")


def make_calc():
    """TODO 2 — the calculator tool node.

      • Pull the expression from ``state["action"].split(":", 1)[1].strip()``.
      • Evaluate it with ``_safe_eval(ast.parse(expr, mode="eval").body)`` (catch exceptions and
        return a ``"calc error: ..."`` observation instead of crashing).
      • Tidy whole floats to ints, and return ``{"observations": [f"calc('{expr}') = {value}"]}``.
    """
    raise NotImplementedError("TODO 2 — implement the calculator tool node")


def build_research_agent(client: LLMClient, *, search=offline_search):
    """TODO 3 — wire the agent + both tool nodes into a compiled LangGraph loop.

      • ``graph = StateGraph(ResearchAgentState)``
      • add nodes "agent" (make_agent(client)), "search" (make_search(search)), "calc" (make_calc())
      • ``graph.set_entry_point("agent")``
      • conditional edges from "agent" via ``route_agent`` → {"search": "search", "calc": "calc", "end": END}
      • edges "search" → "agent" and "calc" → "agent"  (each tool reports back — the loop)
      • ``return graph.compile()``
    """
    raise NotImplementedError("TODO 3 — build and compile the multi-tool graph")


def run_agent(query: str, *, client: LLMClient | None = None) -> dict[str, Any]:
    from orchestrakit.core.providers.scripted import ScriptedProvider

    client = client or LLMClient(
        ScriptedProvider([f"SEARCH: {query}", "CALC: 24 * 7",
                          f"ANSWER: Based on the search and the calculation, here is '{query}'."]),
        model="scripted")
    app = build_research_agent(client)
    return app.invoke({"query": query, "observations": [], "steps": 0},
                      config={"recursion_limit": 2 * MAX_STEPS + 2})


def main() -> None:  # pragma: no cover
    import sys

    query = " ".join(sys.argv[1:]) or "how do langgraph agents work, and what is 24*7?"
    final = run_agent(query)
    print(f"Q: {query}\n")
    for obs in final.get("observations", []):
        print(f"  · {obs}")
    print(f"\nSUMMARY: {final.get('summary', '(none)')}  (steps={final.get('steps')})")


if __name__ == "__main__":
    main()
