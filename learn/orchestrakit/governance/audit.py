# OrchestraKit · Chapter 15 — Security & Governance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Audit log — an append-only, tamper-evident record of every governed action and its outcome.

You cannot govern what you cannot see after the fact. The audit log answers "who did what, when, and
was it allowed?" — for debugging, incident response, and compliance (the EU AI Act's record-keeping
obligations, discussed in the chapter). It is deliberately append-only: entries are never edited or
deleted, so the trail is trustworthy.

Two security properties were added in Chapter 15:

  - *Tamper-evidence* via a SHA-256 hash chain. Each entry stores the hash of the previous entry
    (`prev_hash`) plus a hash over its own canonical fields (`entry_hash`). Modifying or removing any
    entry breaks the chain, which `verify()` detects. This is a lightweight blockchain-style ledger,
    not a defence against an attacker who can rewrite the whole list — but it makes silent edits
    obvious.
  - *Secret redaction* via `redact_secrets()`, applied to the action payload before it is recorded,
    so API keys, passwords, and bearer tokens never land in the audit trail.
"""

from __future__ import annotations

import hashlib
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

from orchestrakit.governance.policy import Action, Decision

# Fixed root of the hash chain. The first entry's prev_hash is this genesis value.
GENESIS_HASH = "0" * 64

# Patterns for obvious secrets. Order matters: more specific patterns first. Each entry maps a
# compiled regex to the replacement that hides the sensitive value while keeping the surrounding
# text readable.
_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # OpenAI-style API keys: sk-... (optionally sk-proj-...).
    (re.compile(r"sk-[A-Za-z0-9_-]{8,}"), "sk-***REDACTED***"),
    # Bearer tokens in an Authorization header value.
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]+"), "Bearer ***REDACTED***"),
    # key=value style secrets (password=, token=, api_key=, secret=).
    (
        re.compile(r"(?i)\b(password|passwd|pwd|token|api[_-]?key|secret)\s*=\s*\S+"),
        r"\1=***REDACTED***",
    ),
]


def redact_secrets(text: str) -> str:
    """Return `text` with obvious secrets (API keys, bearer tokens, password=...) masked.

    Deterministic and side-effect free. Applied to every recorded payload so secrets never enter the
    audit trail. It is intentionally conservative — it hides clear-cut patterns and leaves ordinary
    text untouched."""
    if not text:
        return text
    redacted = text
    for pattern, replacement in _SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


@dataclass(frozen=True, slots=True)
class AuditEntry:
    ts: float
    actor: str
    action: Action
    decision: Decision
    outcome: str  # "executed" | "blocked" | "error: ..."
    prev_hash: str = GENESIS_HASH
    entry_hash: str = ""

    def canonical(self) -> str:
        """A stable string serialization of the entry's content, used to compute `entry_hash`.

        Includes everything that should be tamper-evident: timestamp, actor, the action fields, the
        decision fields, the outcome, and the previous hash (which chains this entry to the one
        before it)."""
        return "|".join(
            [
                f"{self.ts:.6f}",
                self.actor,
                self.action.kind,
                self.action.name,
                self.action.payload,
                self.decision.effect.value,
                self.decision.reason,
                self.decision.rule,
                self.outcome,
                self.prev_hash,
            ]
        )

    def compute_hash(self) -> str:
        """SHA-256 over the canonical serialization."""
        return hashlib.sha256(self.canonical().encode("utf-8")).hexdigest()

    def to_dict(self) -> dict:
        return {
            "ts": round(self.ts, 3),
            "actor": self.actor,
            "kind": self.action.kind,
            "name": self.action.name,
            "payload": self.action.payload,
            "effect": self.decision.effect.value,
            "reason": self.decision.reason,
            "outcome": self.outcome,
            "prev_hash": self.prev_hash,
            "entry_hash": self.entry_hash,
        }


class AuditLog:
    def __init__(self, *, now: Callable[[], float] = time.time) -> None:
        self._now = now
        self._entries: list[AuditEntry] = []
        self._head: str = GENESIS_HASH  # running hash of the last appended entry

    def record(
        self, action: Action, decision: Decision, outcome: str, *, actor: str = "system"
    ) -> None:
        """Append an entry, redacting secrets in the payload and extending the hash chain."""
        safe_action = replace(action, payload=redact_secrets(action.payload))
        entry = AuditEntry(self._now(), actor, safe_action, decision, outcome, prev_hash=self._head)
        entry = replace(entry, entry_hash=entry.compute_hash())
        self._entries.append(entry)
        self._head = entry.entry_hash

    def verify(self) -> bool:
        """Recompute the hash chain and return False if any entry was modified or removed.

        Walks the entries in order, checking that each `prev_hash` matches the previous entry's
        `entry_hash` (the chain is intact) and that each `entry_hash` matches a fresh hash of its
        content (the entry was not edited)."""
        prev = GENESIS_HASH
        for entry in self._entries:
            if entry.prev_hash != prev:
                return False
            if entry.compute_hash() != entry.entry_hash:
                return False
            prev = entry.entry_hash
        return True

    @property
    def head(self) -> str:
        """The current head hash of the chain (genesis if empty)."""
        return self._head

    def entries(self) -> list[AuditEntry]:
        return list(self._entries)

    def to_list(self) -> list[dict]:
        return [e.to_dict() for e in self._entries]

    def __len__(self) -> int:
        return len(self._entries)
