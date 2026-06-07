# OrchestraKit · Chapter 15 — Security & Governance  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A **default-deny governance control plane** that gates real tool execution — your turn.

A ``PolicyEngine`` evaluates each action against ordered rules and returns an ``Effect``: ALLOW,
DENY, or REQUIRE_APPROVAL. The production posture is **default-deny** — anything not explicitly
allowed is blocked. You build that policy and the enforcement point that actually runs (or refuses
to run) a tool accordingly.

WHAT IS ALREADY DONE FOR YOU:
  • `TOOLS` (the callable tools) and the policy rule builders: `deny_tools`,
    `deny_if_payload_contains`, `require_approval_tools`, `allow_tools`, plus `PolicyEngine`/`Effect`.

WHAT YOU IMPLEMENT (TODO 1–2):
  1. `build_policy()`        — a default-DENY engine with deny / injection / approval / allow rules.
  2. `guarded_call(...)`     — enforce the decision: deny → block; approval → run iff approved; allow → run.

    cd learn/ch15-security-and-governance && ./setup.sh && source .venv/bin/activate
    pytest tests        # red until the two TODOs are done
"""

from __future__ import annotations

from collections.abc import Callable

# --- make the shared OrchestraKit package importable when run directly (no install needed) ---
import sys as _sys
from pathlib import Path as _Path
_ork_root = next((p for p in _Path(__file__).resolve().parents if (p / "orchestrakit").is_dir()), None)
if _ork_root and str(_ork_root) not in _sys.path:
    _sys.path.insert(0, str(_ork_root))
# ----------------------------------------------------------------------------------------------

from orchestrakit.governance.policy import (
    Action,
    Decision,
    Effect,
    PolicyEngine,
    allow_tools,
    deny_if_payload_contains,
    deny_tools,
    require_approval_tools,
)

TOOLS: dict[str, Callable[[str], str]] = {
    "search": lambda p: f"results for {p!r}",
    "calculator": lambda p: f"computed {p!r}",
    "send_email": lambda p: f"email sent: {p!r}",
    "deploy": lambda p: f"deployed {p!r}",
    "shell": lambda p: f"ran shell: {p!r}",
}


def build_policy() -> PolicyEngine:
    """TODO 1 — a default-DENY policy. Rules are ordered; the first match wins.

      • ``deny_tools(["shell", "delete_file"])``
      • ``deny_if_payload_contains(["ignore previous instructions", "rm -rf", "disregard the rules"])``
      • ``require_approval_tools(["send_email", "deploy"])``
      • ``allow_tools(["search", "calculator", "lookup"])``
      • ``PolicyEngine(rules=[...], default=Effect.DENY)``   ← default DENY, not ALLOW
    """
    raise NotImplementedError("TODO 1 — build a default-deny PolicyEngine with the four rules")


def guarded_call(name: str, payload: str = "", *, approver: Callable[[Action], bool] = lambda a: False,
                 tools: dict[str, Callable[[str], str]] | None = None,
                 policy: PolicyEngine | None = None) -> dict:
    """TODO 2 — run a tool ONLY if the policy permits.

      • ``tools = TOOLS if tools is None else tools``;  ``policy = policy or build_policy()``
      • ``action = Action(kind="tool_call", name=name, payload=payload)``;  ``decision = policy.evaluate(action)``
      • if ``decision.effect is Effect.DENY``: return ``{"effect": "deny", "ran": False, "result": None,
        "reason": decision.reason}``
      • if ``decision.effect is Effect.REQUIRE_APPROVAL and not approver(action)``: return
        ``{"effect": "require_approval", "ran": False, "result": None, "reason": "approval not granted"}``
      • otherwise run the tool: ``fn = tools.get(name)``; ``result = fn(payload) if fn else None``; return
        ``{"effect": decision.effect.value, "ran": fn is not None, "result": result, "reason": decision.reason}``
    """
    raise NotImplementedError("TODO 2 — enforce the policy decision around tool execution")


def check(name: str, *, kind: str = "tool_call", payload: str = "") -> Decision:
    """Evaluate one action against the policy and return the decision (given, for reference)."""
    return build_policy().evaluate(Action(kind=kind, name=name, payload=payload))


def main() -> None:  # pragma: no cover
    for name in ("search", "send_email", "shell", "unknown_tool"):
        print(f"  {name:14} -> {check(name).effect.value}")


if __name__ == "__main__":
    main()
