# OrchestraKit · Chapter 3 — Core Agent Patterns
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 3 — multi-tool ReAct + a reflection retry (deterministic)."""

from __future__ import annotations

from react_solver import build_agent, knowledge_base, solve, solve_with_reflection

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.scripted import ScriptedProvider


def _client(script):
    return LLMClient(ScriptedProvider(list(script)), model="scripted")


# --- the custom tool ------------------------------------------------------------------------
def test_knowledge_base_tool_looks_up_and_misses():
    assert knowledge_base.run("speed of light") == "299792458"
    assert "no entry" in knowledge_base.run("flux capacitor")


def test_agent_registers_builtins_plus_custom_tool():
    agent = build_agent(_client(["Final Answer: ok"]))
    names = agent.tools.names()
    assert {"calculator", "word_count", "knowledge_base"} <= set(names)


# --- the multi-tool ReAct loop --------------------------------------------------------------
def test_react_chains_two_tools_then_answers():
    result = solve("Look up the speed of light and multiply it by 2.")
    assert result.answer == "599584916"
    assert result.tool_calls == 2                       # knowledge_base, then calculator
    used = [s.action for s in result.steps if s.action]
    assert used == ["knowledge_base", "calculator"]     # in that order
    assert result.steps[-1].is_final


# --- the reflection retry -------------------------------------------------------------------
def test_reflection_accepts_a_good_first_answer():
    client = _client(["Final Answer: 8"])
    out = solve_with_reflection("give me an even number", client=client,
                                check=lambda a: int(a) % 2 == 0)
    assert out.accepted and out.attempts == 1


def test_reflection_retries_then_accepts():
    client = _client(["Final Answer: 7", "Final Answer: 8"])  # first rejected, second accepted
    out = solve_with_reflection("give me an even number", client=client,
                                check=lambda a: int(a) % 2 == 0, max_retries=1)
    assert out.accepted and out.attempts == 2
    assert out.answer == "8"


def test_reflection_gives_up_after_max_retries():
    client = _client(["Final Answer: 7", "Final Answer: 9"])  # both odd → both rejected
    out = solve_with_reflection("give me an even number", client=client,
                                check=lambda a: int(a) % 2 == 0, max_retries=1)
    assert not out.accepted and out.attempts == 2
