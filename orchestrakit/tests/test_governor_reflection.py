# OrchestraKit — package unit tests: the Governor control plane and the Reflection pattern
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
from __future__ import annotations

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.governance.governor import build_demo_governor
from orchestrakit.governance.policy import Action
from orchestrakit.patterns.reflection import ReflectionAgent


def _act(name: str, payload: str = "") -> Action:
    return Action(kind="tool_call", name=name, payload=payload)


# --- Governor: policy + approval + kill switch ----------------------------------------------
# Governor.authorize returns a (allowed: bool, reason: str) tuple.
def test_governor_authorizes_a_safe_action():
    gov = build_demo_governor(approver=lambda a: True)
    allowed, reason = gov.authorize(_act("search", "agents"))
    assert allowed is True and reason


def test_governor_blocks_an_approval_action_when_the_approver_refuses():
    gov = build_demo_governor(approver=lambda a: False)
    allowed, _reason = gov.authorize(_act("send_email", "hi"))
    assert allowed is False  # approval required, but refused


def test_kill_switch_denies_everything():
    gov = build_demo_governor(approver=lambda a: True)
    gov.engage_kill_switch()
    allowed, reason = gov.authorize(_act("search", "anything"))  # even a normally-safe action
    assert allowed is False and "kill switch" in reason.lower()


# --- Reflection: draft → critique → revise --------------------------------------------------
def test_reflection_agent_runs_a_critique_loop():
    # scripted: an initial draft, a critique, then a revised answer
    client = LLMClient(
        ScriptedProvider(["draft v1", "CRITIQUE: tighten it", "revised final answer", "APPROVED"]),
        model="scripted",
    )
    agent = ReflectionAgent("reflector", client, max_rounds=2)
    result = agent.run("write a short paragraph about agents")
    assert str(result).strip()  # produced a final, refined answer
