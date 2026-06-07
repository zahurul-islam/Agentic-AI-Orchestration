# OrchestraKit · Chapter 4 — Single-Agent Architecture  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A **stateful, multi-tool single agent** on real LangGraph.

A research agent that, each turn, decides among *several* actions — SEARCH the corpus, CALC an
arithmetic expression, or ANSWER — and carries its growing list of observations as **working
memory** in the graph state. Unlike a single self-loop, the agent's decision **routes** to one of
two different tool nodes, which is the essence of single-agent architecture: one policy, a state
channel, and a fan-out to typed tools, all bounded by a step budget.

    query → agent ──(SEARCH)──▶ search ─┐
                  ──(CALC)────▶ calc  ──┤──▶ agent ──(ANSWER | budget)──▶ END

OrchestraKit supplies the LLM client and the search corpus; this file is the LangGraph wiring.

    python solution/research_agent.py "how do langgraph agents work, and what is 24*7?"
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

MAX_STEPS = 5  # loop budget: never more than this many agent turns (bounded termination)


# region state
class ResearchAgentState(TypedDict, total=False):
    """The agent's state. ``observations`` is the agent's **working memory** — a reduced channel
    (``Annotated[list, operator.add]``) so each tool result is appended across loop iterations
    instead of overwriting the last."""

    query: str
    observations: Annotated[list[str], operator.add]
    action: str       # the agent's latest decision ("SEARCH: ...", "CALC: ...", or "ANSWER: ...")
    summary: str
    steps: int
# endregion


# region agent
def make_agent(client: LLMClient):
    """The agent node: look at the query + observations so far, and choose the next action."""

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
    """Multi-way router: send the agent's chosen action to the matching tool, or finish.

    Returns "search" or "calc" while the agent asks for a tool and the budget remains; otherwise
    "end" (the agent answered, emitted something unrecognized, or hit the step budget)."""
    action = state.get("action", "")
    verb = action.split(":", 1)[0].strip().upper()
    if state.get("steps", 0) >= MAX_STEPS:
        return "end"
    if verb == "SEARCH":
        return "search"
    if verb == "CALC":
        return "calc"
    return "end"
# endregion


# region search
def make_search(search=offline_search):
    """Tool node: run the agent's search query and append the result to working memory."""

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
    """Tool node: evaluate the agent's arithmetic expression and append the result."""

    def calc_node(state: ResearchAgentState) -> dict[str, Any]:
        expr = state["action"].split(":", 1)[1].strip()
        try:
            value = _safe_eval(ast.parse(expr, mode="eval").body)
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            obs = f"calc('{expr}') = {value}"
        except Exception:
            obs = f"calc error: cannot evaluate {expr!r}"
        return {"observations": [obs]}

    return calc_node
# endregion


# region build
def build_research_agent(client: LLMClient, *, search=offline_search):
    """Wire the agent + two tool nodes into a compiled LangGraph single-agent loop."""
    graph = StateGraph(ResearchAgentState)
    graph.add_node("agent", make_agent(client))
    graph.add_node("search", make_search(search))
    graph.add_node("calc", make_calc())
    graph.set_entry_point("agent")
    graph.add_conditional_edges(
        "agent", route_agent, {"search": "search", "calc": "calc", "end": END})
    graph.add_edge("search", "agent")     # each tool reports back to the agent — the loop
    graph.add_edge("calc", "agent")
    return graph.compile()
# endregion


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
