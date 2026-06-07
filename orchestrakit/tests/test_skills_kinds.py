# OrchestraKit — package unit tests: skill kinds (LLMSkill, ToolSkill)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Coverage tests for the two ready-made skill kinds in skills/kinds.py."""

from __future__ import annotations

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.message import Role
from orchestrakit.core.providers.scripted import ScriptedProvider
from orchestrakit.skills.base import SkillContext
from orchestrakit.skills.kinds import LLMSkill, ToolSkill
from orchestrakit.tools.base import Tool
from orchestrakit.tools.registry import ToolRegistry


def _client(*replies: str) -> LLMClient:
    return LLMClient(ScriptedProvider(list(replies)), model="scripted")


def _echo_tool(name: str = "echo") -> Tool:
    return Tool(name=name, description=f"{name}s its input", func=lambda s: f"{name}:{s}")


# --- LLMSkill -------------------------------------------------------------------------------
def test_llmskill_runs_a_single_model_call_and_reports_skill():
    skill = LLMSkill(name="summarize", description="summarize text", system_prompt="You summarize.")
    ctx = SkillContext(client=_client("a short summary"))
    result = skill.run("the long text", ctx)
    assert result.output == "a short summary"
    assert result.skill == "summarize"
    assert "tokens" in result.metadata


def test_llmskill_template_formats_the_task_into_the_user_message():
    captured: list = []

    class _RecordingProvider(ScriptedProvider):
        def complete(self, messages, *, model, **options):
            captured.append(list(messages))
            return super().complete(messages, model=model, **options)

    client = LLMClient(_RecordingProvider(["done"]), model="scripted")
    skill = LLMSkill(
        name="qa",
        description="answer",
        system_prompt="persona",
        template="Question: {task}",
    )
    skill.run("why?", SkillContext(client=client))
    sent = captured[0]
    assert sent[0].role is Role.SYSTEM and sent[0].content == "persona"
    assert sent[1].role is Role.USER and sent[1].content == "Question: why?"


def test_llmskill_default_template_passes_task_through_verbatim():
    captured: list = []

    class _RecordingProvider(ScriptedProvider):
        def complete(self, messages, *, model, **options):
            captured.append(list(messages))
            return super().complete(messages, model=model, **options)

    client = LLMClient(_RecordingProvider(["x"]), model="scripted")
    LLMSkill(name="s", description="d", system_prompt="p").run(
        "raw task", SkillContext(client=client)
    )
    assert captured[0][1].content == "raw task"


def test_skill_spec_and_repr_are_useful_for_routing():
    skill = LLMSkill(name="outline", description="outline a topic", system_prompt="p")
    assert skill.spec() == "- outline: outline a topic"
    assert "outline" in repr(skill)


# --- ToolSkill ------------------------------------------------------------------------------
def test_toolskill_inherits_name_and_description_from_the_tool():
    skill = ToolSkill(_echo_tool("calc"))
    assert skill.name == "calc"
    assert skill.description == "calcs its input"


def test_toolskill_allows_name_and_description_overrides():
    skill = ToolSkill(_echo_tool("calc"), name="calculator", description="does math")
    assert skill.name == "calculator" and skill.description == "does math"


def test_toolskill_falls_back_to_direct_tool_call_without_registry():
    skill = ToolSkill(_echo_tool("echo"))
    # No tools in context → direct .run() path.
    result = skill.run("hello", SkillContext(client=_client()))
    assert result.output == "echo:hello"
    assert result.skill == "echo"
    assert result.metadata == {"tool": "echo"}


def test_toolskill_prefers_the_registry_path_when_tool_is_registered():
    tool = _echo_tool("echo")
    registry = ToolRegistry()
    registry.register(tool)
    skill = ToolSkill(tool)
    result = skill.run("world", SkillContext(client=_client(), tools=registry))
    assert result.output == "echo:world"
    assert result.metadata["tool"] == "echo"


def test_toolskill_uses_direct_call_when_registry_lacks_the_tool():
    tool = _echo_tool("echo")
    other = _echo_tool("other")
    registry = ToolRegistry()
    registry.register(other)  # registry exists but does NOT contain `echo`
    skill = ToolSkill(tool)
    result = skill.run("z", SkillContext(client=_client(), tools=registry))
    assert result.output == "echo:z"  # fell back to direct tool.run()
