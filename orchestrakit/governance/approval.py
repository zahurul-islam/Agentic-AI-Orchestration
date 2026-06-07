# OrchestraKit · Chapter 15 — Security & Governance
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Human-in-the-loop approval gate.

When policy says REQUIRE_APPROVAL, a human (not the agent) must decide. Two modes:

  - *auto* (an `approver` callback) — for CLIs, tests, and trusted automation: decide synchronously.
  - *human* (no callback) — the request is queued as PENDING and the action is blocked until a
    person calls `approve()` / `deny()` (e.g. via an API endpoint). Default-deny while pending: an
    un-approved sensitive action does NOT run.

Default-deny is the safe choice. An approval gate that lets the action through "for now" while it
waits for a human is not a gate.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from orchestrakit.governance.policy import Action


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"


@dataclass(slots=True)
class ApprovalRequest:
    id: str
    action: Action
    status: ApprovalStatus = ApprovalStatus.PENDING
    decided_by: str | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "tool": self.action.name,
            "payload": self.action.payload,
            "status": self.status.value,
            "decided_by": self.decided_by,
        }


class ApprovalGate:
    def __init__(self, approver: Callable[[Action], bool] | None = None) -> None:
        self.approver = approver
        self._requests: dict[str, ApprovalRequest] = {}

    def resolve(self, action: Action) -> bool:
        """Return True if the action is approved. In human mode, queues it and returns False."""
        req = ApprovalRequest(id=uuid.uuid4().hex[:12], action=action)
        self._requests[req.id] = req
        if self.approver is not None:
            ok = bool(self.approver(action))
            req.status = ApprovalStatus.APPROVED if ok else ApprovalStatus.DENIED
            req.decided_by = "auto"
            return ok
        return False  # human mode: pending, blocked until a person approves

    # --- human-mode operations -------------------------------------------------------------
    def pending(self) -> list[ApprovalRequest]:
        return [r for r in self._requests.values() if r.status is ApprovalStatus.PENDING]

    def approve(self, request_id: str, by: str = "human") -> bool:
        return self._decide(request_id, ApprovalStatus.APPROVED, by)

    def deny(self, request_id: str, by: str = "human") -> bool:
        return self._decide(request_id, ApprovalStatus.DENIED, by)

    def _decide(self, request_id: str, status: ApprovalStatus, by: str) -> bool:
        req = self._requests.get(request_id)
        if req is None or req.status is not ApprovalStatus.PENDING:
            return False
        req.status = status
        req.decided_by = by
        return True

    def get(self, request_id: str) -> ApprovalRequest | None:
        return self._requests.get(request_id)
