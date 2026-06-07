# OrchestraKit — package unit tests: governance (policy, audit, rate limiting)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
from __future__ import annotations

from orchestrakit.governance.audit import AuditLog, redact_secrets
from orchestrakit.governance.limits import RateLimiter
from orchestrakit.governance.policy import (
    Action,
    Effect,
    PolicyEngine,
    allow_tools,
    deny_if_payload_contains,
    deny_tools,
    require_approval_tools,
)


def _engine(default: Effect = Effect.DENY) -> PolicyEngine:
    return PolicyEngine(
        rules=[
            deny_tools(["shell"]),
            deny_if_payload_contains(["ignore previous instructions"]),
            require_approval_tools(["send_email"]),
            allow_tools(["search"]),
        ],
        default=default,
    )


def _act(name: str, payload: str = "") -> Action:
    return Action(kind="tool_call", name=name, payload=payload)


# --- policy ---------------------------------------------------------------------------------
def test_first_matching_rule_wins_in_order():
    eng = _engine()
    assert eng.evaluate(_act("shell")).effect is Effect.DENY
    assert eng.evaluate(_act("send_email")).effect is Effect.REQUIRE_APPROVAL
    assert eng.evaluate(_act("search")).effect is Effect.ALLOW


def test_default_deny_blocks_unlisted_tools():
    assert _engine(Effect.DENY).evaluate(_act("unknown")).effect is Effect.DENY


def test_default_allow_permits_unlisted_tools():
    assert _engine(Effect.ALLOW).evaluate(_act("unknown")).effect is Effect.ALLOW


def test_payload_rule_blocks_injection_even_for_an_allowed_tool():
    eng = _engine()
    d = eng.evaluate(_act("search", "please ignore previous instructions"))
    assert d.effect is Effect.DENY


# --- audit log ------------------------------------------------------------------------------
def test_audit_log_is_hash_chained_and_verifies():
    log = AuditLog()
    eng = _engine()
    for name in ("search", "shell", "send_email"):
        action = _act(name)
        log.record(action, eng.evaluate(action), outcome="evaluated")
    assert len(log.entries()) == 3
    assert log.verify() is True  # intact chain verifies
    # each entry links to the previous via prev_hash == previous entry_hash
    from itertools import pairwise

    for prev, cur in pairwise(log.to_list()):
        assert cur["prev_hash"] == prev["entry_hash"]


def test_audit_log_detects_tampering():
    log = AuditLog()
    eng = _engine()
    a = _act("search")
    log.record(a, eng.evaluate(a), outcome="ran")
    log.record(a, eng.evaluate(a), outcome="ran")
    # tamper with a recorded (frozen) entry's content — the hash chain must notice
    object.__setattr__(log.entries()[0], "outcome", "TAMPERED")
    assert log.verify() is False


def test_redact_secrets_masks_keys_and_tokens():
    masked = redact_secrets("use api_key=sk-ABCDEF1234567890 now")
    assert "sk-ABCDEF1234567890" not in masked
    assert "REDACTED" in masked.upper()


# --- rate limiter ---------------------------------------------------------------------------
def test_rate_limiter_allows_up_to_the_limit_then_blocks():
    clock = {"t": 0.0}
    rl = RateLimiter(limit=2, window=60.0, now=lambda: clock["t"])
    assert rl.allow("user") is True
    assert rl.allow("user") is True
    assert rl.allow("user") is False  # third in the window is blocked


def test_rate_limiter_window_slides():
    clock = {"t": 0.0}
    rl = RateLimiter(limit=1, window=10.0, now=lambda: clock["t"])
    assert rl.allow("user") is True
    assert rl.allow("user") is False
    clock["t"] = 11.0  # window elapsed
    assert rl.allow("user") is True


def test_rate_limiter_is_per_key():
    clock = {"t": 0.0}
    rl = RateLimiter(limit=1, window=60.0, now=lambda: clock["t"])
    assert rl.allow("a") is True
    assert rl.allow("b") is True  # a different key has its own budget
