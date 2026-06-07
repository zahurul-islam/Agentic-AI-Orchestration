# OrchestraKit — package unit tests: tools (Tool, registry, builtins, decorator, errors)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
from __future__ import annotations

import pytest

from orchestrakit.tools import ToolRegistry, default_tools
from orchestrakit.tools.base import Tool, ToolInputError, tool


def test_tool_decorator_infers_name_and_description():
    @tool
    def reverse(text: str) -> str:
        """Reverse the input string."""
        return text[::-1]

    assert isinstance(reverse, Tool)
    assert reverse.name == "reverse"
    assert reverse.description.startswith("Reverse the input")
    assert reverse.run("abc") == "cba"


def test_tool_decorator_with_explicit_metadata():
    @tool(name="calc", description="Evaluate arithmetic.", side_effect="read", idempotent=True)
    def calculator(expr: str) -> str:
        return str(sum(int(n) for n in expr.split("+")))

    assert calculator.name == "calc" and calculator.side_effect == "read"
    assert calculator.run("2+3") == "5"


def test_tool_rejects_invalid_side_effect():
    with pytest.raises(ValueError):
        Tool(name="bad", description="x", func=lambda s: s, side_effect="nonsense")


def test_default_tools_are_registered_and_callable():
    reg = ToolRegistry(default_tools())
    assert {"calculator", "word_count", "reverse"} <= set(reg.names())
    assert reg.call("calculator", "2 * (3 + 4)") == "14"
    assert reg.call("word_count", "the quick brown fox") == "4"


def test_registry_register_and_lookup():
    reg = ToolRegistry([])

    @tool
    def echo(text: str) -> str:
        "Echo."
        return text

    reg.register(echo)
    assert "echo" in reg and reg.get("echo") is echo


def test_registry_turns_a_tool_error_into_an_observation_not_a_crash():
    @tool
    def explode(text: str) -> str:
        "Always fails."
        raise ToolInputError("bad input")

    reg = ToolRegistry([explode])
    observation = reg.call("explode", "x")  # must NOT raise — the loop keeps going
    assert isinstance(observation, str) and observation


def test_registry_renders_specs_for_the_prompt():
    reg = ToolRegistry(default_tools())
    specs = reg.render_specs()
    assert "calculator" in specs and "word_count" in specs
