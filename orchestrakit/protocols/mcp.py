# OrchestraKit · Chapter 11 — Agent Protocols: MCP & A2A
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Model Context Protocol (MCP), from scratch — exposing tools over a standard wire format.

MCP is "USB-C for AI tools": a standard so that *any* MCP-aware client (Claude Desktop, IDEs, other
agents) can discover and call *your* tools without bespoke glue. Under the hood it's plain
**JSON-RPC 2.0** with a few well-known methods:

    initialize   -> handshake; server announces its capabilities
    tools/list   -> the catalog: each tool's name, description, and JSON-Schema for its input
    tools/call   -> invoke a tool by name with arguments; returns content blocks

We implement a transport-agnostic `MCPServer` that turns an OrchestraKit `ToolRegistry` into those
method handlers. Mount it over HTTP (the app does), pipe it over stdio, or drive it directly in
tests — the message shape is identical, because that shape *is* MCP. (The official `mcp` SDK,
available via the `[mcp]` extra, speaks the same protocol; see `mcp_stdio.py`.)

**Transports.** The current MCP transports are **stdio** (local subprocess) and **Streamable HTTP**
(a single HTTP endpoint that may upgrade to SSE for server-to-client streaming). The older
**HTTP+SSE** two-endpoint transport is now *legacy* and kept only for backward compatibility.

The advertised protocol revision is configurable (default `DEFAULT_PROTOCOL_VERSION`) so the server
can target a current revision while still initializing older clients — during `initialize` we echo
the version we support rather than rejecting an older client's requested revision. MCP content parts
use ``{"type": "text"}`` (this is correct for MCP, unlike A2A which uses ``kind``).
"""

from __future__ import annotations

from typing import Any

from orchestrakit.tools.registry import ToolRegistry

#: Current MCP protocol revision we advertise by default. Older revisions are still accepted.
DEFAULT_PROTOCOL_VERSION = "2025-06-18"

#: Backwards-compatible alias for the previously hard-coded constant.
PROTOCOL_VERSION = DEFAULT_PROTOCOL_VERSION

# JSON-RPC 2.0 error codes
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602


def _result(req_id: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


class MCPServer:
    """Serves a ToolRegistry over MCP's JSON-RPC methods."""

    def __init__(
        self,
        tools: ToolRegistry,
        *,
        name: str = "orchestrakit",
        version: str = "0.11.0",
        protocol_version: str = DEFAULT_PROTOCOL_VERSION,
    ):
        self.tools = tools
        self.name = name
        self.version = version
        self.protocol_version = protocol_version

    def _tool_schema(self, tool) -> dict:
        # Prefer the tool's declared JSON Schema; otherwise fall back to the default
        # single-string "input" shape that every OrchestraKit tool accepts.
        input_schema = getattr(tool, "input_schema", None) or {
            "type": "object",
            "properties": {"input": {"type": "string", "description": "the tool input"}},
            "required": ["input"],
        }
        return {
            "name": tool.name,
            "description": tool.description,
            "inputSchema": input_schema,
        }

    def handle(self, request: dict) -> dict | None:
        """Process one JSON-RPC request. Returns a response dict, or None for notifications."""
        if request.get("jsonrpc") != "2.0" or "method" not in request:
            return _error(request.get("id"), INVALID_REQUEST, "invalid JSON-RPC request")

        req_id = request.get("id")
        method = request["method"]
        params = request.get("params") or {}

        # Notifications (no id) we simply acknowledge by doing nothing.
        if method == "notifications/initialized":
            return None

        if method == "initialize":
            # We echo *our* supported revision rather than rejecting an older client's requested
            # version, so legacy clients can still initialize against this server.
            return _result(
                req_id,
                {
                    "protocolVersion": self.protocol_version,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": self.name, "version": self.version},
                },
            )

        if method == "tools/list":
            return _result(req_id, {"tools": [self._tool_schema(t) for t in self.tools]})

        if method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments") or {}
            if not isinstance(name, str):
                return _error(req_id, INVALID_PARAMS, "missing tool name")
            observation = self.tools.call(name, str(arguments.get("input", "")))
            is_error = observation.startswith(("Error", "Error running"))
            return _result(
                req_id,
                {
                    "content": [{"type": "text", "text": observation}],
                    "isError": is_error,
                },
            )

        return _error(req_id, METHOD_NOT_FOUND, f"method not found: {method}")
