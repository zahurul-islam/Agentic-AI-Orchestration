# OrchestraKit — package unit tests: patterns (ReAct loop)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
from __future__ import annotations

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.patterns.react import ReActAgent
from orchestrakit.tools import ToolRegistry, default_tools


def _agent(script: list[str], *, max_steps: int = 6) -> ReActAgent:
    client = LLMClient(ScriptedProvider(script), model="scripted")
    return ReActAgent(
        "reasoner", client=client, tools=ToolRegistry(default_tools()), max_steps=max_steps
    )


def test_react_calls_a_tool_then_answers():
    agent = _agent(
        [
            "Thought: compute it.\nAction: calculator\nAction Input: 24 * 7 + 3",
            "Thought: done.\nFinal Answer: 171",
        ]
    )
    result = agent.run("What is 24 * 7 + 3?")
    assert result.answer == "171"
    assert result.tool_calls == 1
    assert result.steps[-1].is_final


def test_react_stops_at_max_steps_without_a_final_answer():
    # the model never emits a Final Answer — the loop must terminate at the budget
    agent = _agent(["Thought: loop.\nAction: calculator\nAction Input: 1 + 1"] * 10, max_steps=3)
    result = agent.run("loop forever")
    assert result.stopped_reason == "max_steps"
    assert len([s for s in result.steps if s.action]) == 3


def test_react_treats_unparseable_output_as_a_final_answer():
    agent = _agent(["just some prose with no Action or Final Answer markers"])
    result = agent.run("q")
    assert result.steps[-1].is_final
