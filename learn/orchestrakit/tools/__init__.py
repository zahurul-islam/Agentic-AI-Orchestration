# OrchestraKit · Chapter 3 — Core Agent Patterns
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Tool system: the Tool type, the @tool decorator, the registry, and offline built-ins.

Public surface:
- ``Tool`` / ``tool``: the callable abstraction and its decorator (now with structured metadata).
- ``ToolRegistry``: the capability boundary; ``call`` (string path) + ``call_structured`` (typed).
- ``ToolResult``: the typed outcome returned by ``call_structured``.
- ``IdempotencyStore``: in-memory dedup store backing idempotency keys.
- ``ToolError`` and subclasses: typed errors a tool may raise.
"""

from __future__ import annotations

from orchestrakit.tools.base import (
    Tool,
    ToolError,
    ToolExecutionError,
    ToolInputError,
    ToolTimeoutError,
    tool,
)
from orchestrakit.tools.builtins import calculator, default_tools, reverse, word_count
from orchestrakit.tools.registry import IdempotencyStore, ToolRegistry, ToolResult

__all__ = [
    "IdempotencyStore",
    "Tool",
    "ToolError",
    "ToolExecutionError",
    "ToolInputError",
    "ToolRegistry",
    "ToolResult",
    "ToolTimeoutError",
    "calculator",
    "default_tools",
    "reverse",
    "tool",
    "word_count",
]
