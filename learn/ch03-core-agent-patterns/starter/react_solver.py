# OrchestraKit · Chapter 3 — Core Agent Patterns  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Two core agent patterns, together: **ReAct** and **Reflection** — your turn.

ReAct drives a Thought → Action → Observation loop over a real `ToolRegistry`. You make it solve a
task that needs TWO tools in sequence (look a value up, then compute with it), then wrap it in a
Reflection loop: a verifier accepts or rejects the answer, and on rejection the agent retries with
the rejection as feedback.

WHAT IS ALREADY DONE FOR YOU:
  • `ReActAgent` (the Thought/Action/Observation loop) and `ToolRegistry` / `default_tools`.
  • `ScriptedProvider` plays the model's side of each trace, so everything is deterministic.
  • `ReflectionResult` and the scripted two-tool `CANNED` trace.

WHAT YOU IMPLEMENT (TODO 1–3):
  1. `knowledge_base` — a custom `@tool` that looks a numeric constant up in `_FACTS`.
  2. `build_agent`    — register the custom tool alongside the built-ins, wire a `ReActAgent`.
  3. `solve_with_reflection` — run ReAct, and on a failed `check` retry with feedback.

    cd learn/ch03-core-agent-patterns && ./setup.sh && source .venv/bin/activate
    pytest tests        # red until the three TODOs are done
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

# --- make the shared OrchestraKit package importable when run directly (no install needed) ---
import sys as _sys
from pathlib import Path as _Path
_ork_root = next((p for p in _Path(__file__).resolve().parents if (p / "orchestrakit").is_dir()), None)
if _ork_root and str(_ork_root) not in _sys.path:
    _sys.path.insert(0, str(_ork_root))
# ----------------------------------------------------------------------------------------------

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.patterns.react import ReActAgent, ReActResult
from orchestrakit.tools import ToolRegistry, default_tools
from orchestrakit.tools.base import tool


_FACTS = {
    "speed of light": "299792458",       # metres per second
    "seconds in a day": "86400",
    "minutes in a week": "10080",
    "earth radius km": "6371",
}


# TODO 1 — turn this into a Tool with the `@tool` decorator.
#   • Decorate it: ``@tool(name="knowledge_base", description="Look up a known numeric constant ...")``
#   • Body: return ``_FACTS.get(query.strip().lower(), f"no entry for {query.strip()!r}")``.
#   • Remember: a Tool's func is str -> str.
def knowledge_base(query: str) -> str:
    """Look up a known numeric constant by name, e.g. 'speed of light'."""
    raise NotImplementedError("TODO 1 — make knowledge_base a @tool that looks up _FACTS")


def build_agent(client: LLMClient, *, max_steps: int = 6) -> ReActAgent:
    """TODO 2 — wire a ReAct agent over the built-in tools PLUS knowledge_base.

      • ``registry = ToolRegistry(default_tools())``
      • ``registry.register(knowledge_base)``
      • return ``ReActAgent(name="reasoner", client=client, tools=registry, max_steps=max_steps)``
    """
    raise NotImplementedError("TODO 2 — register the custom tool and wire the ReActAgent")


@dataclass
class ReflectionResult:
    answer: str
    attempts: int
    accepted: bool
    react: ReActResult


def solve_with_reflection(
    task: str,
    *,
    client: LLMClient,
    check: Callable[[str], bool],
    max_retries: int = 1,
) -> ReflectionResult:
    """TODO 3 — run ReAct, and on a failed `check` reflect + retry up to `max_retries` times.

    Sketch:
        agent = build_agent(client)
        result = agent.run(task)
        attempts = 1
        while not check(result.answer) and attempts <= max_retries:
            feedback = f"{task}\\n\\nA previous attempt answered {result.answer!r}, which was " \\
                       f"rejected. Reconsider and answer correctly."
            result = agent.run(feedback)
            attempts += 1
        return ReflectionResult(result.answer, attempts, check(result.answer), result)
    """
    raise NotImplementedError("TODO 3 — implement the verify-and-retry reflection loop")


# A scripted two-tool trace: look the constant up, then compute with it, then answer.
CANNED = [
    "Thought: I need the speed of light first.\nAction: knowledge_base\nAction Input: speed of light",
    "Thought: Now multiply 299792458 by 2.\nAction: calculator\nAction Input: 299792458 * 2",
    "Thought: The product answers the task.\nFinal Answer: 599584916",
]


def solve(task: str, *, client: LLMClient | None = None) -> ReActResult:
    client = client or LLMClient(ScriptedProvider(CANNED), model="scripted")
    return build_agent(client).run(task)


def main() -> None:  # pragma: no cover
    import sys

    task = " ".join(sys.argv[1:]) or "Look up the speed of light and multiply it by 2."
    result = solve(task)
    for i, step in enumerate(result.steps):
        if step.is_final:
            print(f"[{i}] Final Answer: {step.final_answer}")
        else:
            print(f"[{i}] Action: {step.action}({step.action_input}) -> {step.observation}")
    print(f"\nanswer={result.answer}  tool_calls={result.tool_calls}")


if __name__ == "__main__":
    main()
