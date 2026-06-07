# OrchestraKit · Chapter 15 — Security & Governance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Governor + GovernedToolRegistry — the control plane around the capability boundary.

The `Governor` is the single chokepoint every action passes through: kill switch → policy →
approval → audit. `GovernedToolRegistry` wraps a Chapter-3 `ToolRegistry` and routes every
`call()` through the Governor, while quacking exactly like a `ToolRegistry` (same `call` / `names`
/ `render_specs` / iteration), so it drops into the `LeadAgent`, skills, and the MCP server with no
other changes. Governance is added by *substitution*, not by editing every call site — the payoff
of having coded against the registry interface since Chapter 3.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

from orchestrakit.governance.approval import ApprovalGate
from orchestrakit.governance.audit import AuditLog
from orchestrakit.governance.egress import filter_outbound
from orchestrakit.governance.limits import RateLimiter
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
from orchestrakit.tools.base import Tool
from orchestrakit.tools.registry import ToolRegistry


class Governor:
    """Authorizes actions: kill switch → rate limit → policy → approval, recording every verdict.

    An optional `rate_limiter` caps how often each (actor, tool) pair may act; exceeding the cap is
    denied with a clear reason. Leave it None to disable rate limiting (the teaching default)."""

    def __init__(
        self,
        policy: PolicyEngine,
        gate: ApprovalGate,
        audit: AuditLog,
        *,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        self.policy = policy
        self.gate = gate
        self.audit = audit
        self.rate_limiter = rate_limiter
        self.kill_switch = False  # emergency stop: when True, everything is denied

    def engage_kill_switch(self, engaged: bool = True) -> None:
        self.kill_switch = engaged

    def authorize(self, action: Action, *, actor: str = "agent") -> tuple[bool, str]:
        """Authorize an action, returning ``(allowed, reason)``.

        Terminal *blocked* decisions (kill switch, rate limit, policy DENY, declined approval) are
        audited here, exactly once. *Permitted* decisions (ALLOW, or an approved sensitive tool) are
        NOT recorded here — the caller runs the tool and records the real outcome via
        :meth:`record_outcome`, so an approved-and-executed call yields exactly one ``allow`` entry
        rather than a duplicate ``require_approval`` one (no second policy re-evaluation)."""
        allowed, reason, _decision = self._decide(action, actor=actor)
        return allowed, reason

    def _decide(self, action: Action, *, actor: str = "agent") -> tuple[bool, str, Decision]:
        """The full pipeline. Returns ``(allowed, reason, effective_decision)``.

        ``effective_decision`` is what the caller should record on the *outcome* entry: for an
        approved sensitive tool it is an ALLOW decision (it ran *because* it was approved), so the
        audit reads coherently and is never re-evaluated after the fact (avoiding a TOCTOU gap)."""
        if self.kill_switch:
            decision = Decision(Effect.DENY, "kill switch engaged", "kill_switch")
            self.audit.record(action, decision, "blocked", actor=actor)
            return False, "kill switch engaged", decision

        if self.rate_limiter is not None:
            key = f"{actor}:{action.name}"
            if not self.rate_limiter.allow(key):
                reason = f"rate limit exceeded for {key!r}"
                decision = Decision(Effect.DENY, reason, "rate_limiter")
                self.audit.record(action, decision, "blocked", actor=actor)
                return False, reason, decision

        decision = self.policy.evaluate(action)
        if decision.effect is Effect.ALLOW:
            return True, decision.reason, decision  # caller executes, then records the outcome
        if decision.effect is Effect.DENY:
            self.audit.record(action, decision, "blocked", actor=actor)
            return False, decision.reason, decision
        # REQUIRE_APPROVAL
        approved = self.gate.resolve(action)
        if approved:
            # It ran because a human approved it: the *effective* outcome decision is ALLOW. The
            # caller records the single execution entry; we do not double-record here.
            effective = Decision(Effect.ALLOW, "approved", decision.rule)
            return True, "approved", effective
        # Declined / still pending → terminal block, audited once here.
        self.audit.record(action, decision, "blocked", actor=actor)
        return False, "awaiting/declined approval", decision

    def record_outcome(
        self, action: Action, decision: Decision, outcome: str, *, actor: str = "agent"
    ) -> None:
        """Record the outcome of a permitted action exactly once (no policy re-evaluation)."""
        self.audit.record(action, decision, outcome, actor=actor)


class GovernedToolRegistry:
    """A ToolRegistry-compatible wrapper that enforces a Governor on every tool call."""

    def __init__(self, inner: ToolRegistry, governor: Governor, *, actor: str = "agent") -> None:
        self._inner = inner
        self.governor = governor
        self.actor = actor

    # --- the governed path -----------------------------------------------------------------
    def call(self, name: str, action_input: str) -> str:
        action = Action(kind="tool_call", name=name, payload=action_input)
        ok, reason, decision = self.governor._decide(action, actor=self.actor)
        if not ok:
            # Blocked → an observation, not a crash (same discipline as Chapter 3's registry).
            # The block was already audited inside _decide(); do not record it twice.
            return f"Blocked by policy: {reason}"
        output = self._inner.call(name, action_input)
        # Egress control: redact secrets the tool may emit and strip exfiltration to off-list
        # domains. This filters what the agent actually *returns*, not just the audit payload.
        output = filter_outbound(output)
        outcome = "error" if output.startswith("Error") else "executed"
        # Record the outcome exactly once, using the *effective* decision (ALLOW for an approved
        # sensitive tool) — no second policy.evaluate(), so the audit can't drift (TOCTOU-safe).
        self.governor.record_outcome(action, decision, outcome, actor=self.actor)
        return output

    # --- delegate the rest so this is a drop-in ToolRegistry -------------------------------
    def get(self, name: str) -> Tool | None:
        return self._inner.get(name)

    def __contains__(self, name: object) -> bool:
        return name in self._inner

    def __iter__(self) -> Iterator[Tool]:
        return iter(self._inner)

    def __len__(self) -> int:
        return len(self._inner)

    def names(self) -> list[str]:
        return self._inner.names()

    def render_specs(self) -> str:
        return self._inner.render_specs()


# --- default control planes ------------------------------------------------------------------

# Tools considered sensitive enough to require a human's sign-off before they run.
SENSITIVE_TOOLS = ["shell", "send_email", "delete_file", "deploy"]
# Payload patterns that are denied outright, no approval possible.
FORBIDDEN_PATTERNS = ["rm -rf", "drop table", "; rm ", "sudo "]
# The safe, read-only builtins that are explicitly allowed under a default-deny posture.
# `fetch_url` is an *allowed* read tool — summarising fetched pages is the research app's purpose —
# but it is constrained by an egress domain allow-list (see `egress.py`), so being policy-ALLOWED
# does not let it exfiltrate to an off-list domain. This is the §15.8 indirect-injection scenario:
# the capability is legitimate; the egress control bounds what flows through it.
SAFE_BUILTIN_TOOLS = ["calculator", "word_count", "reverse", "fetch_url"]


def build_demo_governor(
    *, approver: Callable[[Action], bool] | None = None, rate_limiter: RateLimiter | None = None
) -> Governor:
    """The teaching / demo control plane (allow-by-default).

    Reproduces the original permissive behaviour: deny obvious-destructive payloads, gate sensitive
    tools on a human, and ALLOW everything else. Convenient for demos where unknown tools should
    still run. NOT recommended for production — prefer `build_default_governor()` (default-deny)."""
    policy = PolicyEngine(
        [
            deny_if_payload_contains(FORBIDDEN_PATTERNS),
            require_approval_tools(SENSITIVE_TOOLS),
        ],
        default=Effect.ALLOW,
    )
    return Governor(policy, ApprovalGate(approver=approver), AuditLog(), rate_limiter=rate_limiter)


def build_default_governor(
    *, approver: Callable[[Action], bool] | None = None, rate_limiter: RateLimiter | None = None
) -> Governor:
    """The PRODUCTION control plane (default-deny / allow-list posture).

    Nothing runs unless it is explicitly permitted:

      - dangerous payload patterns are DENIED outright (highest priority);
      - safe read-only builtins (calculator, word_count, reverse) are ALLOWED;
      - sensitive tools (shell, send_email, delete_file, deploy) REQUIRE human approval;
      - everything else — including unknown tools — is DENIED by the default.

    Pass `approver` for auto-decisions (CLIs/tests) and `rate_limiter` to cap call rates."""
    policy = PolicyEngine(
        [
            deny_if_payload_contains(FORBIDDEN_PATTERNS),
            deny_tools([]),  # reserved hook for an explicit always-deny list
            require_approval_tools(SENSITIVE_TOOLS),
            allow_tools(SAFE_BUILTIN_TOOLS),
        ],
        default=Effect.DENY,
    )
    return Governor(policy, ApprovalGate(approver=approver), AuditLog(), rate_limiter=rate_limiter)
