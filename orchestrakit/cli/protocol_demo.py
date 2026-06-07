# OrchestraKit · Chapter 11 — Agent Protocols: MCP & A2A
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""`protocol-demo` — exercise MCP and A2A against OrchestraKit, offline.

Shows the actual JSON-RPC messages of an MCP session (initialize -> tools/list -> tools/call) and an
A2A exchange (fetch the Agent Card -> send a task), so you can see the wire format both protocols use.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence

from orchestrakit.protocols.a2a import A2AServer, AgentCard, AgentSkill
from orchestrakit.protocols.mcp import MCPServer
from orchestrakit.tools import ToolRegistry, default_tools


def _show(label: str, obj: dict) -> None:
    print(f"{label}: {json.dumps(obj)}")


def main(argv: Sequence[str] | None = None) -> int:
    _ = list(sys.argv[1:] if argv is None else argv)

    print("=== MCP (tools over JSON-RPC) ===")
    mcp = MCPServer(ToolRegistry(default_tools()))
    _show("-> initialize ", {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    _show("<- ", mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}))
    listed = mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    print(f"<- tools/list: {[t['name'] for t in listed['result']['tools']]}")
    call = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "calculator", "arguments": {"input": "24 * 7 + 3"}},
    }
    _show("-> tools/call", call)
    _show("<- ", mcp.handle(call))

    print("\n=== A2A (agent-to-agent) ===")
    a2a = A2AServer(
        AgentCard(
            name="calc-agent",
            description="does arithmetic",
            url="/a2a",
            skills=[AgentSkill("calc", "Calculator", "evaluate arithmetic")],
        ),
        handler=lambda text: ToolRegistry(default_tools()).call("calculator", text),
    )
    _show("agent card", a2a.agent_card())
    task = {"id": "t-1", "message": {"role": "user", "parts": [{"type": "text", "text": "6 * 7"}]}}
    _show("-> tasks/send", task)
    _show("<- ", a2a.send_task(task))

    print("\n=== MCP on the OFFICIAL SDK (FastMCP) ===")
    try:
        import asyncio

        from orchestrakit.protocols.mcp_stdio import build_server

        server = build_server()  # real mcp.server.fastmcp.FastMCP
        tools = asyncio.run(server.list_tools())  # queried through the official SDK
        print(
            f"FastMCP('orchestrakit') exposes {len(tools)} tools over MCP: "
            f"{[t.name for t in tools]}"
        )
        print(
            "Run `python -m orchestrakit.protocols.mcp_stdio` to serve them to Claude Desktop/an IDE."
        )
    except ImportError:
        print(
            "MCP SDK not installed (pip install 'orchestrakit[mcp]') — the from-scratch MCPServer "
            "above shows the same wire format the official SDK speaks."
        )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
