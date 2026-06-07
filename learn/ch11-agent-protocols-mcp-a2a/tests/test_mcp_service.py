# OrchestraKit · Chapter 11 — Agent Protocols (MCP & A2A)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Red → green target for Chapter 11 — tools over the real MCP protocol (in-memory transport).

Requires the MCP SDK:  pip install -r requirements.txt
"""

from __future__ import annotations

from mcp_service import build_server, call_tool, list_resources, list_tools, read_resource


async def test_server_advertises_its_tools():
    names = await list_tools(build_server())
    assert {"add", "echo"} <= set(names)


async def test_client_calls_a_tool_over_mcp():
    result = await call_tool(build_server(), "add", {"a": 24, "b": 18})
    assert result == "42"                      # the real MCP round-trip returned the tool's result


async def test_server_advertises_a_resource():
    uris = await list_resources(build_server())
    assert "kb://topics" in uris               # the static resource is discoverable


async def test_client_reads_a_static_resource():
    text = await read_resource(build_server(), "kb://topics")
    assert "mcp" in text and "a2a" in text     # the topics list was read over MCP


async def test_client_reads_a_templated_resource():
    text = await read_resource(build_server(), "kb://entry/mcp")
    assert text.startswith("MCP is a protocol")   # the {topic} template resolved and returned the fact


async def test_echo_tool_round_trips():
    assert await call_tool(build_server(), "echo", {"text": "ping"}) == "ping"
