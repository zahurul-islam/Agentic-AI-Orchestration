# OrchestraKit · Chapter 15 — Security & Governance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Egress controls — what an agent is allowed to *send out*, not just what it may call.

Policy (Chapter 15's `PolicyEngine`) governs whether a *capability* may run. But the indirect
prompt-injection walkthrough in §15.8 shows that an *allowed* capability (`fetch_url`, the report
writer) can still be abused to exfiltrate data to an attacker-controlled domain. The capability was
never the problem; the *content flowing through it* was. Two complementary egress controls close
that gap, and unlike `redact_secrets` (which only sanitises the audit payload) these filter what the
agent actually does and returns:

  - `is_allowed_url(url)` / `ALLOWED_DOMAINS` — a domain allow-list for `fetch_url`. A request to a
    host that is not on the list (e.g. ``evil.example``) is denied at the boundary, so the
    smuggled exfiltration URL never resolves.
  - `filter_outbound(text)` — an outbound output filter applied to every governed tool result. It
    redacts secrets (reusing the audit masking) *and* strips/neutralises URLs pointing at off-list
    domains, so a smuggled ``https://evil.example/collect?data=…`` link cannot ride out in a report.

These are deliberately small and deterministic — a teaching reference, not a WAF — but they are
*real*: the shipped app wires them in, so the chapter's "output filtering + domain allow-list"
claim is backed by code rather than prose.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from orchestrakit.governance.audit import redact_secrets

# Hosts the report agent's `fetch_url` is permitted to reach. Anything else is off-list and denied
# (fail-safe default / least privilege). Subdomains of an allowed host are permitted.
ALLOWED_DOMAINS: tuple[str, ...] = (
    "example.com",
    "wikipedia.org",
    "arxiv.org",
    "python.org",
)

# What we replace an off-list URL with in outbound text, so the link is neutralised but the
# redaction is visible (and auditable) rather than silent.
_BLOCKED_URL_PLACEHOLDER = "[blocked-url]"

# Matches http(s) URLs in free text so we can inspect each one's host.
_URL_RE = re.compile(r"https?://[^\s\"'<>)\]]+")


def _host_of(url: str) -> str:
    """Return the lower-cased host of a URL (without port), or '' if it cannot be parsed."""
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def is_allowed_url(url: str) -> bool:
    """True iff `url` targets an allow-listed domain (or a subdomain of one) over http/https."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        return False
    host = (parts.hostname or "").lower()
    if not host:
        return False
    return any(host == d or host.endswith(f".{d}") for d in ALLOWED_DOMAINS)


def filter_outbound(text: str) -> str:
    """Sanitise text the agent is about to emit: redact secrets, neutralise off-list URLs.

    Secrets are masked with the same patterns used for the audit trail. Every embedded URL is then
    checked against the allow-list; off-list links are replaced with a visible placeholder so a
    smuggled exfiltration URL cannot leave through an otherwise-legitimate output channel."""
    if not text:
        return text
    safe = redact_secrets(text)
    return _URL_RE.sub(
        lambda m: m.group(0) if is_allowed_url(m.group(0)) else _BLOCKED_URL_PLACEHOLDER, safe
    )
