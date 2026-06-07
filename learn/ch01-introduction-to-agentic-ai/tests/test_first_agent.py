# OrchestraKit · Chapter 1 — Introduction to Agentic AI
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 1 — a tool-using agent that closes the perceive→reason→act loop.

The tests pin the three things that make this an *agent* and not a chatbot: it calls tools (acts on
the world), it feeds results back and loops (re-perceives), and it stops (a bounded loop, not an
infinite one).
"""

from __future__ import annotations

from first_agent import Action, ToolAgent, parse_action, serialize_action, solve

from orchestrakit.core.message import Message


# --- the multi-step loop end to end ---------------------------------------------------------
def test_calc_goal_loops_then_answers():
    result = solve("what is 12 * (3 + 4)?")
    assert result.answer == "84"
    assert result.steps == 2                      # one tool call, then finish
    assert result.transcript[0][0].startswith("CALL calc")
    assert result.transcript[-1][0].startswith("FINAL:")


def test_word_count_tool():
    result = solve("how many words in 'the quick brown fox jumps'")
    assert result.answer == "5"


def test_lookup_tool():
    result = solve("define orchestration")
    assert "coordinating" in result.answer.lower()


def test_unknown_request_finishes_in_one_step_with_help():
    result = solve("sing me something")
    assert result.steps == 1
    assert "look up" in result.answer.lower()


# --- the three beats in isolation -----------------------------------------------------------
def test_reason_emits_a_tool_command_for_an_arithmetic_goal():
    agent = ToolAgent()
    messages = agent.perceive("what is 2 + 2?", history=[])
    command = agent.reason(messages)
    assert command.startswith("CALL calc")


def test_reason_finishes_once_a_tool_has_reported_back():
    agent = ToolAgent()
    # perceive a goal PLUS a prior tool observation — the policy should now finalize.
    messages = agent.perceive("what is 2 + 2?", history=[Message.tool("4")])
    assert agent.reason(messages) == "FINAL: 4"


def test_act_runs_the_tool_and_returns_a_tool_message():
    agent = ToolAgent()
    msg = agent.act('CALL calc {"expr": "2 + 2"}')
    assert msg.role is Message.tool("x").role     # role is TOOL
    assert msg.content == "4"


def test_act_handles_an_unknown_tool_without_crashing():
    agent = ToolAgent()
    msg = agent.act('CALL nope {}')
    assert "unknown tool" in msg.content


# --- the stop condition ---------------------------------------------------------------------
def test_step_budget_bounds_the_loop():
    # a goal that needs a tool, but only ONE step allowed → it cannot reach FINAL in time.
    agent = ToolAgent(max_steps=1)
    result = agent.run("what is 2 + 2?")
    assert result.steps == 1
    assert "budget" in result.answer.lower()


# --- the action protocol round-trips --------------------------------------------------------
def test_action_serialize_parse_round_trip():
    call = Action("call", tool="calc", args={"expr": "1+1"})
    assert parse_action(serialize_action(call)) == call
    final = Action("final", answer="done")
    assert parse_action(serialize_action(final)) == final
