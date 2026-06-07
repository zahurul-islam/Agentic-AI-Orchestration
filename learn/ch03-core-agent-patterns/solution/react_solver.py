# OrchestraKit · Chapter 3 — Core Agent Patterns  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Two core agent patterns, working together: **ReAct** and **Reflection**.

ReAct (Reason + Act) is the loop you previewed by hand in Chapter 1, now driven by an LLM over a
real `ToolRegistry`: the model emits ``Thought / Action / Action Input``, the registry runs the
tool, the observation is fed back, and the loop repeats until ``Final Answer``. Here you make it do
something a single tool cannot: a task that needs **two different tools in sequence** — look a value
up, then compute with it.

Reflection adds a verifier on top: after ReAct answers, a check decides whether the answer is
acceptable; if not, the agent gets the rejection as feedback and tries again. This is the smallest
useful self-correction loop, and it is why agents can recover from a bad first attempt instead of
confidently returning it.

Everything is deterministic and offline: a `ScriptedProvider` plays the model's side of each trace.

    cd learn/ch03-core-agent-patterns && ./setup.sh && source .venv/bin/activate
    python solution/react_solver.py "Look up the speed of light and multiply it by 2."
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


# region tool
# A custom tool: a tiny read-only knowledge base. The `@tool` decorator turns a `str -> str`
# function into a Tool; the FIRST docstring line is the description the model reads to decide when
# to call it, so it must be precise.
_FACTS = {
    "speed of light": "299792458",       # metres per second
    "seconds in a day": "86400",
    "minutes in a week": "10080",
    "earth radius km": "6371",
}


@tool(name="knowledge_base", description="Look up a known numeric constant by name, e.g. 'speed of light'.")
def knowledge_base(query: str) -> str:
    """Look up a known numeric constant by name, e.g. 'speed of light'."""
    return _FACTS.get(query.strip().lower(), f"no entry for {query.strip()!r}")
# endregion


# region build
def build_agent(client: LLMClient, *, max_steps: int = 6) -> ReActAgent:
    """Wire a ReAct agent over the built-in tools PLUS our custom knowledge_base tool."""
    registry = ToolRegistry(default_tools())
    registry.register(knowledge_base)
    return ReActAgent(name="reasoner", client=client, tools=registry, max_steps=max_steps)
# endregion


# region reflect
@dataclass
class ReflectionResult:
    """The outcome of a verify-and-retry loop around ReAct."""

    answer: str
    attempts: int
    accepted: bool
    react: ReActResult  # the trace of the FINAL attempt


def solve_with_reflection(
    task: str,
    *,
    client: LLMClient,
    check: Callable[[str], bool],
    max_retries: int = 1,
) -> ReflectionResult:
    """Run ReAct; if `check(answer)` rejects the result, reflect and retry up to `max_retries` times.

    The reflection step is deliberately simple: re-pose the task with the rejected answer attached as
    feedback, so the model is told what not to repeat. Chapter 7 generalises this to many critics.
    """
    agent = build_agent(client)
    result = agent.run(task)
    attempts = 1
    while not check(result.answer) and attempts <= max_retries:
        feedback = (f"{task}\n\nA previous attempt answered {result.answer!r}, which was rejected. "
                    f"Reconsider and answer correctly.")
        result = agent.run(feedback)
        attempts += 1
    return ReflectionResult(answer=result.answer, attempts=attempts,
                            accepted=check(result.answer), react=result)
# endregion


# region run
# A scripted two-tool trace: look the constant up, then compute with it, then answer.
CANNED = [
    "Thought: I need the speed of light first.\nAction: knowledge_base\nAction Input: speed of light",
    "Thought: Now multiply 299792458 by 2.\nAction: calculator\nAction Input: 299792458 * 2",
    "Thought: The product answers the task.\nFinal Answer: 599584916",
]


def solve(task: str, *, client: LLMClient | None = None) -> ReActResult:
    """Run the ReAct loop on ``task`` and return the result (answer + step trace)."""
    client = client or LLMClient(ScriptedProvider(CANNED), model="scripted")
    return build_agent(client).run(task)
# endregion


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
