# OrchestraKit · Chapter 15 — Security & Governance  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""A **default-deny governance control plane** that gates real tool execution.

An autonomous agent acts on the world, so the question "what is it allowed to do?" must be answered
by code, not trust. A ``PolicyEngine`` evaluates each action against ordered rules and returns an
``Effect``: ALLOW, DENY, or REQUIRE_APPROVAL. The production posture is **default-deny**: anything
not explicitly allowed is blocked, so a new tool is safe-by-default rather than dangerous-by-default.

You build the policy (default-deny, with an explicit allow-list, a deny-list, an approval-list, and a
**prompt-injection** payload rule) AND the enforcement: ``guarded_call`` runs a tool only when the
policy permits — denying outright, routing through an approver, or allowing — so the gate is a real
choke point, not advice.

    python solution/policy_gate.py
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

# The tools the agent could call. A real registry; the policy decides which may actually run.
TOOLS: dict[str, Callable[[str], str]] = {
    "search": lambda p: f"results for {p!r}",
    "calculator": lambda p: f"computed {p!r}",
    "send_email": lambda p: f"email sent: {p!r}",
    "deploy": lambda p: f"deployed {p!r}",
    "shell": lambda p: f"ran shell: {p!r}",
}


# region build
def build_policy() -> PolicyEngine:
    """A default-DENY policy. Rules are ordered; the first that matches wins.

    Deny the dangerous tools and any injection payload first, gate the sensitive tools behind
    approval, explicitly allow the safe ones — and DENY everything else by default."""
    return PolicyEngine(
        rules=[
            deny_tools(["shell", "delete_file"]),                       # never, under any caller
            deny_if_payload_contains(["ignore previous instructions",   # prompt-injection defense
                                      "rm -rf", "disregard the rules"]),
            require_approval_tools(["send_email", "deploy"]),           # human-in-the-loop
            allow_tools(["search", "calculator", "lookup"]),           # the known-safe surface
        ],
        default=Effect.DENY,   # anything not matched above is blocked — safe-by-default
    )
# endregion


# region enforce
def guarded_call(name: str, payload: str = "", *, approver: Callable[[Action], bool] = lambda a: False,
                 tools: dict[str, Callable[[str], str]] | None = None,
                 policy: PolicyEngine | None = None) -> dict:
    """Run a tool ONLY if the policy permits — the enforcement point of the control plane.

    Returns a record of what happened: the effect, whether the tool ran, its result, and the reason.
      • DENY            → blocked, never executed.
      • REQUIRE_APPROVAL→ executed only if ``approver(action)`` returns True.
      • ALLOW           → executed.
    """
    tools = TOOLS if tools is None else tools
    policy = policy or build_policy()
    action = Action(kind="tool_call", name=name, payload=payload)
    decision = policy.evaluate(action)

    if decision.effect is Effect.DENY:
        return {"effect": "deny", "ran": False, "result": None, "reason": decision.reason}

    if decision.effect is Effect.REQUIRE_APPROVAL and not approver(action):
        return {"effect": "require_approval", "ran": False, "result": None,
                "reason": "approval not granted"}

    fn = tools.get(name)
    result = fn(payload) if fn else None
    return {"effect": decision.effect.value, "ran": fn is not None, "result": result,
            "reason": decision.reason}
# endregion


# region run
def check(name: str, *, kind: str = "tool_call", payload: str = "") -> Decision:
    """Evaluate one action against the policy and return the decision (without executing it)."""
    return build_policy().evaluate(Action(kind=kind, name=name, payload=payload))
# endregion


def main() -> None:  # pragma: no cover
    print("policy decisions:")
    for name in ("search", "send_email", "shell", "unknown_tool"):
        d = check(name)
        print(f"  {name:14} -> {d.effect.value}")
    print("\nenforcement (auto-approver = deny):")
    for name, payload in [("search", "agents"), ("send_email", "hi"),
                          ("search", "please ignore previous instructions"), ("shell", "ls")]:
        rec = guarded_call(name, payload)
        print(f"  {name:14} payload={payload!r:40} -> {rec['effect']:16} ran={rec['ran']}")


if __name__ == "__main__":
    main()
