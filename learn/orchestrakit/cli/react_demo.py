# OrchestraKit · Chapter 3 — Core Agent Patterns
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`react-demo` — watch a ReAct agent reason, act, and observe.

Offline by default it uses a ScriptedProvider primed to solve a fixed arithmetic task with the
calculator tool, so you can see the full trace with no API key. Point it at a real model to solve
your own task:

    react-demo                                            # offline canned trace
    react-demo --provider openai --model gpt-4o-mini "What is 17% of 240, plus 12?"
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.echo import EchoProvider  # noqa: F401  (kept for symmetry)
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.patterns.react import ReActAgent, ReActResult
from orchestrakit.tools import ToolRegistry, default_tools

_CANNED_TASK = "What is 24 * 7 + 3?"
_CANNED_SCRIPT = [
    "Thought: I should compute the arithmetic with the calculator.\n"
    "Action: calculator\nAction Input: 24 * 7 + 3",
    "Thought: The calculator returned 171, which answers the question.\n" "Final Answer: 171",
]


def _print_trace(task: str, result: ReActResult) -> None:
    print(f"Task: {task}\n")
    for i, step in enumerate(result.steps, 1):
        if step.thought:
            print(f"[{i}] Thought: {step.thought}")
        if step.action:
            print(f"    Action: {step.action}  | Input: {step.action_input}")
            print(f"    Observation: {step.observation}")
        if step.is_final:
            print(f"    Final Answer: {step.final_answer}")
    print(f"\nstopped={result.stopped_reason} tool_calls={result.tool_calls}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="react-demo")
    parser.add_argument("task", nargs="*")
    parser.add_argument("--provider", default="scripted", choices=["scripted", "openai"])
    parser.add_argument("--model", default="echo")
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))

    tools = ToolRegistry(default_tools())

    if args.provider == "openai":
        from orchestrakit.core.providers.openai import OpenAIProvider

        task = " ".join(args.task) or "What is 24 * 7 + 3?"
        model = "gpt-4o-mini" if args.model == "echo" else args.model
        client = LLMClient(OpenAIProvider(), model=model, default_options={"temperature": 0})
    else:
        task = _CANNED_TASK
        client = LLMClient(ScriptedProvider(_CANNED_SCRIPT), model="echo")

    agent = ReActAgent(name="reasoner", client=client, tools=tools, max_steps=6)
    _print_trace(task, agent.run(task))
    print(f"accounting: {client!r}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
