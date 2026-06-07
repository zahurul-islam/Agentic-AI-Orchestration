# OrchestraKit · Chapter 3 — Core Agent Patterns
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A few safe, offline built-in tools — enough to demonstrate ReAct without a network.

The calculator is the canonical ReAct demo tool. We implement it with a restricted AST evaluator
rather than `eval()`, because handing a language model a raw `eval` is a remote-code-execution
vulnerability waiting to happen (Chapter 15 returns to tool sandboxing in earnest).

Note that an AST allowlist stops code *execution* but not resource *exhaustion*: an expression such
as `9**9**9` uses only allowed nodes yet hangs the process by materializing a gigantic integer. We
therefore also bound the exponent (`_MAX_EXPONENT`); production tools must additionally bound result
magnitude and wall-clock time (see `timeout_s`).
"""

from __future__ import annotations

import ast
import operator
from collections.abc import Callable
from typing import Any

from orchestrakit.tools.base import Tool, tool

# The largest exponent the calculator will evaluate. An AST allowlist stops code *execution*, but
# not resource *exhaustion*: `9**9**9` is all-allowed nodes yet materializes an astronomically large
# integer that exhausts CPU and memory before it can return. Allowlisting node types is necessary but
# not sufficient — a safe evaluator must also bound operand magnitude (and, in production, wall-clock
# time; see `timeout_s` in §3.4.1). We cap the exponent to a small constant here.
_MAX_EXPONENT = 100


def _safe_pow(base: float, exponent: float) -> float:
    if exponent > _MAX_EXPONENT:
        raise ValueError(
            f"exponent too large (>{_MAX_EXPONENT}); refusing to avoid resource exhaustion"
        )
    return operator.pow(base, exponent)


# Only these operators are allowed. No names, calls, attributes, or subscripts. The values are a mix
# of binary and unary operators, so the call signature is intentionally broad.
_OPS: dict[type[ast.AST], Callable[..., Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: _safe_pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval_node(node.operand))
    raise ValueError("unsupported expression")


@tool(
    name="calculator",
    description="Evaluate an arithmetic expression, e.g. '24 * 7 + 3'.",
    side_effect="read",
    idempotent=True,
    input_schema={
        "type": "object",
        "properties": {"input": {"type": "string", "description": "an arithmetic expression"}},
        "required": ["input"],
    },
)
def calculator(expr: str) -> str:
    tree = ast.parse(expr.strip(), mode="eval")
    result = _eval_node(tree.body)
    # present integers without a trailing .0
    if isinstance(result, float) and result.is_integer():
        result = int(result)
    return str(result)


@tool(
    name="word_count",
    description="Count the words in the given text.",
    side_effect="read",
    idempotent=True,
    input_schema={
        "type": "object",
        "properties": {"input": {"type": "string", "description": "the text to count words in"}},
        "required": ["input"],
    },
)
def word_count(text: str) -> str:
    return str(len(text.split()))


@tool(
    name="reverse",
    description="Reverse the given text.",
    side_effect="read",
    idempotent=True,
    input_schema={
        "type": "object",
        "properties": {"input": {"type": "string", "description": "the text to reverse"}},
        "required": ["input"],
    },
)
def reverse(text: str) -> str:
    return text[::-1]


def default_tools() -> list[Tool]:
    """The offline built-in toolset used by demos and tests."""
    return [calculator, word_count, reverse]
