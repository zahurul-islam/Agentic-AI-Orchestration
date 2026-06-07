# OrchestraKit · Chapter 3 — Core Agent Patterns
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Tools — how an agent acts on the world.

A *tool* is a named, described function the agent can call. The description matters as much as the
code: it is what the LLM reads to decide *whether* and *how* to use the tool. The core contract is
deliberately simple — a tool takes one string (the "action input") and returns a string
(the "observation") — because that maps cleanly onto how ReAct-style agents emit actions, and a
string-in/string-out boundary is trivial to log, replay, and sandbox.

That narrow ``Σ*→Σ*`` shape is the right altitude for *reasoning*, but real tools also carry
*metadata* the runtime needs to act safely: a JSON Schema for the input, whether the call is a
read or a side-effecting write, whether it is idempotent, and a timeout. We attach that metadata as
OPTIONAL fields whose defaults preserve the original behaviour, and we add a small hierarchy of
typed errors so callers can distinguish a bad *input* from a failed *execution* from a *timeout*.
Richer typed/JSON-schema dispatch arrives with MCP (Chapter 11); this is the foundation it builds on.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import overload


class ToolError(Exception):
    """Base class for errors a tool may raise. The registry turns these into observations."""


class ToolInputError(ToolError):
    """The action input was malformed or failed schema/precondition validation."""


class ToolExecutionError(ToolError):
    """The tool ran but failed (the underlying operation errored)."""


class ToolTimeoutError(ToolError):
    """The tool exceeded its configured ``timeout_s`` and was abandoned."""


# Allowed side-effect classifications. "read" tools are safe to retry freely;
# "write" mutates local/owned state; "external" reaches out (email, payment, API).
_SIDE_EFFECTS = ("read", "write", "external")


@dataclass(frozen=True, slots=True)
class Tool:
    """A callable the agent can invoke by name.

    Parameters
    ----------
    name: short identifier the model emits as `Action: <name>`.
    description: one line telling the model what the tool does and what input it expects.
    func: the implementation — takes the action input string, returns an observation string.
    input_schema: optional JSON Schema describing the input. ``None`` means "a plain string".
    side_effect: one of ``"read"`` | ``"write"`` | ``"external"`` (default ``"read"``).
    idempotent: whether calling twice with the same input is equivalent to calling once.
    timeout_s: optional wall-clock limit (seconds) enforced by the registry; ``None`` = no limit.
    """

    name: str
    description: str
    func: Callable[[str], str]
    input_schema: dict | None = None
    side_effect: str = "read"
    idempotent: bool = True
    timeout_s: float | None = None

    def __post_init__(self) -> None:
        if self.side_effect not in _SIDE_EFFECTS:
            raise ValueError(
                f"side_effect must be one of {_SIDE_EFFECTS}, got {self.side_effect!r}"
            )

    def run(self, action_input: str) -> str:
        """Execute the tool, returning the observation string.

        May raise :class:`ToolError` (or subclasses); the registry catches those so they become
        observations rather than crashing the reasoning loop. Timeouts are enforced by the registry,
        not here, because they require concurrency the tool itself should not have to know about.
        """
        return str(self.func(action_input))

    def spec(self) -> str:
        """One-line spec rendered into the agent's prompt."""
        return f"- {self.name}: {self.description}"


@overload
def tool(_func: Callable[[str], str]) -> Tool: ...
@overload
def tool(
    _func: None = ...,
    *,
    name: str | None = ...,
    description: str | None = ...,
    input_schema: dict | None = ...,
    side_effect: str = ...,
    idempotent: bool = ...,
    timeout_s: float | None = ...,
) -> Callable[[Callable[[str], str]], Tool]: ...
def tool(
    _func: Callable[[str], str] | None = None,
    *,
    name: str | None = None,
    description: str | None = None,
    input_schema: dict | None = None,
    side_effect: str = "read",
    idempotent: bool = True,
    timeout_s: float | None = None,
) -> Callable[[Callable[[str], str]], Tool] | Tool:
    """Decorator that turns a `def f(x: str) -> str` into a Tool.

    Usage:
        @tool
        def reverse(text: str) -> str:
            "Reverse the input string."
            return text[::-1]

        @tool(name="calc", description="Evaluate arithmetic, e.g. '2 * (3 + 4)'.")
        def calculator(expr: str) -> str: ...

        @tool(name="send_email", side_effect="external", idempotent=False)
        def send_email(payload: str) -> str: ...
    """

    def wrap(fn: Callable[[str], str]) -> Tool:
        return Tool(
            name=name or fn.__name__,
            description=description or (fn.__doc__ or "").strip().split("\n")[0] or fn.__name__,
            func=fn,
            input_schema=input_schema,
            side_effect=side_effect,
            idempotent=idempotent,
            timeout_s=timeout_s,
        )

    return wrap if _func is None else wrap(_func)
