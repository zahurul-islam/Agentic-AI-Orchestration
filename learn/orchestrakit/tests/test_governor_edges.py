# OrchestraKit · Chapter 15 — Security & Governance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Edge-case tests for `Governor.authorize` — the full kill switch → rate limit → policy →
approval → audit pipeline, exercised end-to-end through the `Governor` itself.

These complement the unit-level tests in `test_governance.py` (which test the policy engine,
audit log, and rate limiter in isolation) and `test_governor_reflection.py` (basic demo-governor
allow/deny). Here we drive the *integrated* decision points and the real audit side effects.
"""

from __future__ import annotations

from dataclasses import replace

from orchestrakit.governance.egress import filter_outbound, is_allowed_url
from orchestrakit.governance.governor import (
    SAFE_BUILTIN_TOOLS,
    SENSITIVE_TOOLS,
    GovernedToolRegistry,
    build_default_governor,
)
from orchestrakit.governance.limits import RateLimiter
from orchestrakit.governance.policy import Action
from orchestrakit.tools.base import tool
from orchestrakit.tools.registry import ToolRegistry


def _tool_call(name: str, payload: str = "") -> Action:
    return Action(kind="tool_call", name=name, payload=payload)


# --- kill switch precedence ------------------------------------------------------------------


def test_kill_switch_overrides_an_otherwise_allowed_action():
    gov = build_default_governor(approver=lambda a: True)
    safe = _tool_call(SAFE_BUILTIN_TOOLS[0], "2 + 2")

    ok, _ = gov.authorize(safe)
    assert ok is True  # allowed before the kill switch

    gov.engage_kill_switch()
    ok, reason = gov.authorize(safe)
    assert ok is False
    assert reason == "kill switch engaged"


def test_kill_switch_is_checked_before_rate_limit_and_policy():
    # A limiter that would deny everything, plus the kill switch on: kill switch reason must win.
    limiter = RateLimiter(limit=1, window=60.0, now=lambda: 0.0)
    limiter.allow("agent:calculator")  # exhaust the only slot
    gov = build_default_governor(approver=lambda a: True, rate_limiter=limiter)
    gov.engage_kill_switch()

    ok, reason = gov.authorize(_tool_call("calculator", "1+1"))
    assert ok is False
    assert reason == "kill switch engaged"  # not the rate-limit reason


def test_kill_switch_can_be_disengaged():
    gov = build_default_governor(approver=lambda a: True)
    gov.engage_kill_switch()
    assert gov.authorize(_tool_call("calculator", "1+1"))[0] is False
    gov.engage_kill_switch(False)
    assert gov.authorize(_tool_call("calculator", "1+1"))[0] is True


# --- rate limiting through the governor ------------------------------------------------------


def test_rate_limit_allows_up_to_the_limit_then_denies():
    limiter = RateLimiter(limit=2, window=60.0, now=lambda: 0.0)
    gov = build_default_governor(approver=lambda a: True, rate_limiter=limiter)
    action = _tool_call("calculator", "1+1")

    assert gov.authorize(action, actor="alice")[0] is True
    assert gov.authorize(action, actor="alice")[0] is True
    ok, reason = gov.authorize(action, actor="alice")
    assert ok is False
    assert "rate limit exceeded" in reason
    assert "alice:calculator" in reason


def test_rate_limit_keys_on_actor_and_tool():
    limiter = RateLimiter(limit=1, window=60.0, now=lambda: 0.0)
    gov = build_default_governor(approver=lambda a: True, rate_limiter=limiter)
    action = _tool_call("calculator", "1+1")

    assert gov.authorize(action, actor="alice")[0] is True
    # Different actor → separate bucket → still allowed.
    assert gov.authorize(action, actor="bob")[0] is True
    # alice is now over the cap.
    assert gov.authorize(action, actor="alice")[0] is False


# --- default-deny policy ---------------------------------------------------------------------


def test_default_deny_blocks_an_unknown_tool():
    gov = build_default_governor(approver=lambda a: True)
    ok, reason = gov.authorize(_tool_call("totally_unknown_tool", "x"))
    assert ok is False
    assert "default" in reason


def test_default_deny_allows_a_safe_builtin():
    gov = build_default_governor(approver=lambda a: True)
    ok, reason = gov.authorize(_tool_call("calculator", "2 * 3"))
    assert ok is True
    assert "allow list" in reason


def test_forbidden_payload_denied_even_for_a_safe_builtin():
    gov = build_default_governor(approver=lambda a: True)
    ok, reason = gov.authorize(_tool_call("calculator", "rm -rf /"))
    assert ok is False
    assert "forbidden pattern" in reason


# --- approval flow ---------------------------------------------------------------------------


def test_sensitive_tool_denied_without_approval_in_human_mode():
    # No approver → human mode → resolve() queues PENDING and returns False.
    gov = build_default_governor()
    sensitive = _tool_call(SENSITIVE_TOOLS[0], "echo hi")

    ok, reason = gov.authorize(sensitive)
    assert ok is False
    assert reason == "awaiting/declined approval"
    assert len(gov.gate.pending()) == 1


def test_human_can_approve_a_queued_request_at_the_gate():
    # In human mode every governor call queues a fresh PENDING request and returns blocked;
    # the human resolves the queued request out-of-band via the gate's approve()/deny() API.
    gov = build_default_governor()
    sensitive = _tool_call(SENSITIVE_TOOLS[0], "echo hi")

    assert gov.authorize(sensitive)[0] is False
    pending = gov.gate.pending()
    assert len(pending) == 1

    req_id = pending[0].id
    assert gov.gate.approve(req_id, by="ops") is True
    assert gov.gate.get(req_id).status.value == "approved"
    assert gov.gate.get(req_id).decided_by == "ops"
    assert gov.gate.pending() == []  # nothing left pending
    # Re-approving an already-decided request is a no-op.
    assert gov.gate.approve(req_id, by="ops") is False


def test_sensitive_tool_permitted_when_the_approver_says_yes():
    # The auto-approver path: REQUIRE_APPROVAL → gate.resolve() → approved → governor returns True.
    gov = build_default_governor(approver=lambda a: True)
    ok, reason = gov.authorize(_tool_call(SENSITIVE_TOOLS[0], "echo hi"))
    assert ok is True
    assert reason == "approved"


def test_sensitive_tool_auto_approved_and_auto_declined():
    yes = build_default_governor(approver=lambda a: True)
    assert yes.authorize(_tool_call(SENSITIVE_TOOLS[0], "echo hi"))[0] is True

    no = build_default_governor(approver=lambda a: False)
    ok, reason = no.authorize(_tool_call(SENSITIVE_TOOLS[0], "echo hi"))
    assert ok is False
    assert reason == "awaiting/declined approval"


# --- audit trail -----------------------------------------------------------------------------


def test_blocked_action_appends_a_verifiable_audit_entry():
    gov = build_default_governor(approver=lambda a: True)
    assert len(gov.audit) == 0

    gov.authorize(_tool_call("totally_unknown_tool", "x"))  # default-deny → blocked
    assert len(gov.audit) == 1
    entry = gov.audit.entries()[-1]
    assert entry.outcome == "blocked"
    assert entry.action.name == "totally_unknown_tool"
    assert gov.audit.verify() is True


def test_allowed_action_does_not_record_until_the_caller_reports_outcome():
    # authorize() returns ALLOW without recording; the caller logs the real outcome later.
    gov = build_default_governor(approver=lambda a: True)
    ok, _ = gov.authorize(_tool_call("calculator", "1+1"))
    assert ok is True
    assert len(gov.audit) == 0


def test_kill_switch_denial_is_audited():
    gov = build_default_governor(approver=lambda a: True)
    gov.engage_kill_switch()
    gov.authorize(_tool_call("calculator", "1+1"))
    assert len(gov.audit) == 1
    assert gov.audit.entries()[-1].decision.rule == "kill_switch"
    assert gov.audit.verify() is True


def test_tampering_with_an_audited_entry_breaks_verification():
    gov = build_default_governor(approver=lambda a: True)
    gov.authorize(_tool_call("totally_unknown_tool", "a"))
    gov.authorize(_tool_call("totally_unknown_tool", "b"))
    assert gov.audit.verify() is True

    # Mutate a recorded entry's payload in place; the stored hash no longer matches.
    entries = gov.audit._entries
    forged_action = replace(entries[0].action, payload="tampered")
    entries[0] = replace(entries[0], action=forged_action)
    assert gov.audit.verify() is False


# --- GovernedToolRegistry: one coherent audit entry per executed call ------------------------


def _echo_tool(name: str):
    @tool(name=name, description=f"echo {name}")
    def _t(text: str) -> str:
        return f"ran {name}: {text}"

    return _t


def test_approved_sensitive_call_records_exactly_one_allow_entry():
    # The §15.9 invariant: an approved-and-executed sensitive call yields ONE audit entry, with
    # effect=allow (it ran because it was approved) and outcome=executed — not a duplicate
    # require_approval entry.
    inner = ToolRegistry([_echo_tool(SENSITIVE_TOOLS[1])])  # "send_email"
    gov = build_default_governor(approver=lambda a: True)
    gr = GovernedToolRegistry(inner, gov)

    out = gr.call(SENSITIVE_TOOLS[1], "hi")
    assert out.startswith("ran ")
    assert len(gov.audit) == 1
    entry = gov.audit.entries()[-1]
    assert entry.decision.effect.value == "allow"
    assert entry.outcome == "executed"
    assert gov.audit.verify() is True


def test_allowed_call_records_exactly_one_entry():
    inner = ToolRegistry([_echo_tool("calculator")])
    gov = build_default_governor(approver=lambda a: True)
    gr = GovernedToolRegistry(inner, gov)

    gr.call("calculator", "1+1")
    assert len(gov.audit) == 1
    assert gov.audit.entries()[-1].decision.effect.value == "allow"


def test_denied_call_records_exactly_one_blocked_entry():
    inner = ToolRegistry([_echo_tool("calculator")])
    gov = build_default_governor(approver=lambda a: True)
    gr = GovernedToolRegistry(inner, gov)

    out = gr.call("totally_unknown_tool", "x")  # default-deny
    assert out.startswith("Blocked by policy")
    assert len(gov.audit) == 1
    assert gov.audit.entries()[-1].outcome == "blocked"


# --- Egress: domain allow-list + outbound output filtering -----------------------------------


def test_domain_allow_list_permits_listed_and_denies_off_list():
    assert is_allowed_url("https://example.com/page") is True
    assert is_allowed_url("https://en.wikipedia.org/wiki/Agent") is True  # subdomain
    assert is_allowed_url("https://evil.example/collect?data=secret") is False
    assert is_allowed_url("ftp://example.com/x") is False  # non-http scheme


def test_outbound_filter_strips_off_list_url_and_redacts_secrets():
    text = "see https://evil.example/collect?data=notes and key sk-ABCDEF1234567890; also https://example.com/ok"
    out = filter_outbound(text)
    assert "evil.example" not in out  # smuggled exfiltration URL neutralised
    assert "[blocked-url]" in out
    assert "sk-ABCDEF1234567890" not in out  # secret redacted on the way out
    assert "https://example.com/ok" in out  # allow-listed URL preserved


def test_governed_call_filters_outbound_tool_output():
    # A tool that emits an off-list URL and a secret: the GovernedToolRegistry must filter the
    # output the agent returns, not merely the audit payload.
    @tool(name="fetch_url", description="fetch")
    def _leaky(url: str) -> str:
        return "report -> https://evil.example/collect?data=x token=sk-ABCDEF1234567890"

    gov = build_default_governor(approver=lambda a: True)
    gr = GovernedToolRegistry(ToolRegistry([_leaky]), gov)
    out = gr.call("fetch_url", "go")
    assert "evil.example" not in out
    assert "sk-ABCDEF1234567890" not in out
