# OrchestraKit · Chapter 11 — Agent Protocols: MCP & A2A
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Agent-to-Agent (A2A), from scratch — letting agents discover and delegate to other agents.

Where MCP connects an agent to *tools*, A2A connects an agent to *other agents*. Two pieces:

  1. Agent Card — a public descriptor advertising who the agent is, what skills it offers, and the
     `url` of its JSON-RPC endpoint, so a client can discover it the way a browser discovers a site.
     In A2A v0.3.0 a deployment serves it at /.well-known/agent-card.json (with the older
     /.well-known/agent.json path as a backward-compat alias). This module returns the card dict via
     ``A2AServer.agent_card()``; publishing it at those well-known paths is the job of the HTTP
     transport layer that wraps this handler (not modelled here — see Chapter 15).
  2. Messaging / tasks — a client sends a message (``message/send``) and the agent does the work,
     returning a Task with a status and result *artifacts*.

CURRENT spec (modelled here): A2A is **JSON-RPC 2.0**. The methods are ``message/send`` and
``message/stream`` (send a message, get a Task), plus ``tasks/get`` and ``tasks/cancel`` to inspect
or cancel a stored task. Message and artifact *parts* use the field ``{"kind": "text", "text": ...}``.

LEGACY: earlier drafts used a REST-ish ``tasks/send`` with parts shaped ``{"type": "text"}``. We keep
``A2AServer.send_task(...)`` as a clearly-labeled DEPRECATED compatibility shim that delegates to the
new JSON-RPC path, so old clients keep working.

The handler is just a callable ``task_text -> result_text``, so any OrchestraKit agent (a LeadAgent,
an engine) can be exposed as an A2A-reachable service in one line.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from orchestrakit.governance.limits import RateLimiter

#: A2A protocol revision we advertise on the Agent Card.
A2A_PROTOCOL_VERSION = "0.3.0"

#: Backwards-compatible alias.
PROTOCOL_VERSION = A2A_PROTOCOL_VERSION

# JSON-RPC 2.0 error codes (shared with MCP's conventions).
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602

# A2A-specific error code (v0.3.0 error set): a task in a terminal state cannot be canceled.
# Corresponds to A2A's ``TaskNotCancelableError``.
TASK_NOT_CANCELABLE = -32002

#: Terminal (accepting) states of the Definition 11.4 task state machine — no transition leaves them.
_TERMINAL_STATES = frozenset({"completed", "failed", "canceled"})


@dataclass(frozen=True, slots=True)
class AgentSkill:
    id: str
    name: str
    description: str


@dataclass(frozen=True, slots=True)
class AgentCard:
    name: str
    description: str
    url: str
    version: str = "0.11.0"
    protocol_version: str = A2A_PROTOCOL_VERSION
    capabilities: dict[str, Any] = field(default_factory=lambda: {"streaming": False})
    skills: list[AgentSkill] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "url": self.url,
            "version": self.version,
            "protocolVersion": self.protocol_version,
            "capabilities": self.capabilities,
            "skills": [
                {"id": s.id, "name": s.name, "description": s.description} for s in self.skills
            ],
        }


def _extract_text(message: dict) -> str:
    """Pull the text out of an A2A message: {role, parts: [{kind:'text', text:'...'}]}.

    Accepts both the current ``kind`` field and the legacy ``type`` field for parts.
    """
    parts = message.get("parts") or []
    out: list[str] = []
    for p in parts:
        kind = p.get("kind", p.get("type", "text"))
        if kind == "text":
            out.append(p.get("text", ""))
    return " ".join(out).strip()


def _result(req_id: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


class A2AServer:
    """Exposes a single handler (task_text -> result_text) as an A2A JSON-RPC agent."""

    def __init__(self, card: AgentCard, handler: Callable[[str], str]) -> None:
        self.card = card
        self.handler = handler
        # Small in-memory task store keyed by task id, so tasks/get and tasks/cancel work.
        self._tasks: dict[str, dict] = {}
        self._counter = 0

    def agent_card(self) -> dict:
        return self.card.to_dict()

    # --- JSON-RPC entry point ------------------------------------------------------------------
    def handle(self, request: dict) -> dict:
        """Process one JSON-RPC request and return a JSON-RPC response.

        Methods: ``message/send``, ``message/stream``, ``tasks/get``, ``tasks/cancel``.
        """
        if request.get("jsonrpc") != "2.0" or "method" not in request:
            return _error(request.get("id"), INVALID_REQUEST, "invalid JSON-RPC request")

        req_id = request.get("id")
        method = request["method"]
        params = request.get("params") or {}

        if method in ("message/send", "message/stream"):
            # Teaching simplification: message/stream is stubbed to the synchronous message/send
            # path, returning one completed Task. A spec-conformant stream returns an SSE sequence of
            # TaskStatusUpdateEvent/TaskArtifactUpdateEvent instead (the streaming gap noted in 11.8).
            return self._handle_message(req_id, params)
        if method == "tasks/get":
            return self._handle_tasks_get(req_id, params)
        if method == "tasks/cancel":
            return self._handle_tasks_cancel(req_id, params)
        return _error(req_id, METHOD_NOT_FOUND, f"method not found: {method}")

    def _next_id(self) -> str:
        self._counter += 1
        return f"task-{self._counter}"

    def _handle_message(self, req_id: Any, params: dict) -> dict:
        message = params.get("message") or {}
        text = _extract_text(message)
        task_id = params.get("id") or message.get("taskId") or self._next_id()
        if not text:
            task: dict[str, Any] = {
                "id": task_id,
                "kind": "task",
                "status": {"state": "failed"},
                "error": "no text in message",
                "artifacts": [],
            }
            self._tasks[task_id] = task
            return _error(req_id, INVALID_PARAMS, "no text in message")

        result = self.handler(text)
        task = {
            "id": task_id,
            "kind": "task",
            "status": {"state": "completed"},
            "artifacts": [
                {
                    "name": "result",
                    "parts": [{"kind": "text", "text": result}],
                }
            ],
        }
        self._tasks[task_id] = task
        return _result(req_id, task)

    def _handle_tasks_get(self, req_id: Any, params: dict) -> dict:
        task_id = params.get("id")
        task = self._tasks.get(task_id) if isinstance(task_id, str) else None
        if task is None:
            return _error(req_id, INVALID_PARAMS, f"task not found: {task_id}")
        return _result(req_id, task)

    def _handle_tasks_cancel(self, req_id: Any, params: dict) -> dict:
        task_id = params.get("id")
        task = self._tasks.get(task_id) if isinstance(task_id, str) else None
        if task is None:
            return _error(req_id, INVALID_PARAMS, f"task not found: {task_id}")
        assert isinstance(task_id, str)  # narrowed: a task was found, so its id is a str key
        # Definition 11.4: terminal states (completed/failed/canceled) admit no outgoing transition,
        # so a completed (or already-canceled/failed) task cannot be canceled — A2A returns
        # TaskNotCancelableError rather than performing an illegal terminal->terminal transition.
        if task["status"]["state"] in _TERMINAL_STATES:
            return _error(req_id, TASK_NOT_CANCELABLE, f"task {task_id} is in a terminal state")
        cancelled = {**task, "status": {"state": "canceled"}}
        self._tasks[task_id] = cancelled
        return _result(req_id, cancelled)

    # --- LEGACY compatibility shim -------------------------------------------------------------
    def send_task(self, payload: dict) -> dict:
        """DEPRECATED legacy ``tasks/send`` shim — kept for backward compatibility only.

        Older A2A clients posted ``{id, message:{role, parts:[{type:'text', text}]}}`` and expected a
        Task back directly (not a JSON-RPC envelope). This delegates to the current ``message/send``
        path and unwraps the result, translating part shapes as needed. New code should call
        :meth:`handle` with a JSON-RPC ``message/send`` request instead.
        """
        req = {
            "jsonrpc": "2.0",
            "id": payload.get("id", "legacy"),
            "method": "message/send",
            "params": {"id": payload.get("id"), "message": payload.get("message") or {}},
        }
        response = self.handle(req)
        if "error" in response:
            return {
                "id": payload.get("id", "task-1"),
                "status": {"state": "failed"},
                "error": response["error"]["message"],
            }
        return response["result"]


# --- Security wrapper ---------------------------------------------------------------------------
# An MCP/A2A endpoint authenticates nothing on its own (Section 11.8): anyone who can reach the port
# can drive the agent. The protocol handler above is deliberately policy-agnostic — auth and rate
# limiting belong in the *layer that wraps it*. ``GuardedA2AServer`` is that layer: a thin shell that
# checks a bearer token and applies a per-token rate cap *before* delegating to ``A2AServer.handle``,
# reusing the governance ``RateLimiter`` of Chapter 15 rather than re-inventing one. This is the
# minimum every endpoint must sit behind before it is reachable beyond ``localhost``; a hardened
# deployment upgrades the token check to OAuth 2.1 or mTLS.

#: JSON-RPC error code returned when a request carries a missing or invalid bearer token.
UNAUTHORIZED = -32001

#: JSON-RPC error code returned when a token exceeds its rate cap.
RATE_LIMITED = -32003


class GuardedA2AServer:
    """Wrap an :class:`A2AServer` with bearer-token auth and per-token rate limiting.

    The caller passes the bearer token (the value of the HTTP ``Authorization: Bearer <token>``
    header, sans the ``Bearer `` prefix) alongside each request. Unknown/missing tokens are rejected
    with ``UNAUTHORIZED``; a token over its cap is rejected with ``RATE_LIMITED`` — both *before* the
    request ever reaches the wrapped handler, so an unauthenticated peer cannot run the agent.
    """

    def __init__(
        self,
        server: A2AServer,
        *,
        tokens: set[str],
        limiter: RateLimiter | None = None,
    ) -> None:
        if not tokens:
            raise ValueError("at least one bearer token is required")
        self._server = server
        self._tokens = frozenset(tokens)
        self._limiter = limiter if limiter is not None else RateLimiter(limit=60, window=60.0)

    def agent_card(self) -> dict:
        # The Agent Card is public discovery metadata (RFC 8615) and is intentionally unauthenticated.
        return self._server.agent_card()

    def handle(self, request: dict, *, token: str | None) -> dict:
        """Authenticate and rate-limit, then delegate to the wrapped server's ``handle``."""
        req_id = request.get("id") if isinstance(request, dict) else None
        if not token or token not in self._tokens:
            return _error(req_id, UNAUTHORIZED, "missing or invalid bearer token")
        if not self._limiter.allow(f"a2a:{token}"):
            return _error(req_id, RATE_LIMITED, "rate limit exceeded")
        return self._server.handle(request)
