# OrchestraKit · Chapter 15 — Security & Governance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Policy — decide whether an agent is allowed to take an action.

Chapter 3 called the `ToolRegistry` the agent's "capability boundary" and promised governance would
live there. This is that governance. Every action an agent wants to take (today: a tool call) is
turned into an `Action` and evaluated by a `PolicyEngine` against ordered rules. The verdict is one
of three effects:

    ALLOW            — proceed
    DENY             — refuse outright (e.g. a forbidden tool, an injection pattern)
    REQUIRE_APPROVAL — pause for a human to decide (human-in-the-loop)

Policy is *deny-able by default per rule but allow-by-default overall* — i.e. nothing is blocked
unless a rule matches. Flip `default` to DENY for an allow-list posture (recommended for anything
that can spend money or touch production).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Effect(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"


@dataclass(frozen=True, slots=True)
class Action:
    kind: str  # e.g. "tool_call"
    name: str  # e.g. the tool name
    payload: str = ""  # the input/arguments
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Decision:
    effect: Effect
    reason: str
    rule: str = "default"


Rule = Callable[[Action], "Decision | None"]  # returns a Decision if it matches, else None


class PolicyEngine:
    def __init__(self, rules: Sequence[Rule] = (), *, default: Effect = Effect.ALLOW) -> None:
        self.rules = list(rules)
        self.default = default

    def evaluate(self, action: Action) -> Decision:
        for rule in self.rules:
            decision = rule(action)
            if decision is not None:
                return decision
        return Decision(self.default, f"no rule matched; default={self.default.value}", "default")


# --- rule builders ---------------------------------------------------------------------------


def deny_tools(names: Sequence[str]) -> Rule:
    wanted = set(names)

    def rule(a: Action) -> Decision | None:
        if a.kind == "tool_call" and a.name in wanted:
            return Decision(Effect.DENY, f"tool {a.name!r} is on the deny list", "deny_tools")
        return None

    return rule


def require_approval_tools(names: Sequence[str]) -> Rule:
    wanted = set(names)

    def rule(a: Action) -> Decision | None:
        if a.kind == "tool_call" and a.name in wanted:
            return Decision(
                Effect.REQUIRE_APPROVAL,
                f"tool {a.name!r} requires human approval",
                "require_approval_tools",
            )
        return None

    return rule


def allow_tools(names: Sequence[str]) -> Rule:
    """Allow-list rule: explicitly ALLOW the named tools. Paired with `default=Effect.DENY` this
    gives a default-deny posture where only known-safe tools are permitted."""
    wanted = set(names)

    def rule(a: Action) -> Decision | None:
        if a.kind == "tool_call" and a.name in wanted:
            return Decision(Effect.ALLOW, f"tool {a.name!r} is on the allow list", "allow_tools")
        return None

    return rule


def deny_if_payload_contains(patterns: Sequence[str]) -> Rule:
    lowered = [p.lower() for p in patterns]

    def rule(a: Action) -> Decision | None:
        low = a.payload.lower()
        for p in lowered:
            if p in low:
                return Decision(
                    Effect.DENY,
                    f"payload contains forbidden pattern {p!r}",
                    "deny_if_payload_contains",
                )
        return None

    return rule
