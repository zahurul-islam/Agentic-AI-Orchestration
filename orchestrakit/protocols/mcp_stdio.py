# OrchestraKit · Chapter 11 — Agent Protocols: MCP & A2A
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Optional: serve OrchestraKit tools over the OFFICIAL MCP SDK via stdio.

This is what you register in Claude Desktop / an IDE (a stdio MCP server). It needs the `[mcp]`
extra (`pip install "orchestrakit[mcp]"`). The import is deferred so the rest of OrchestraKit never
depends on the SDK; the from-scratch `MCPServer` in `mcp.py` covers the tested, transport-agnostic
path. Run as:  python -m orchestrakit.protocols.mcp_stdio
"""

from __future__ import annotations

from orchestrakit.tools import ToolRegistry, default_tools


def build_server(tools: ToolRegistry | None = None):
    """Build an official-SDK FastMCP server exposing the given tools."""
    from mcp.server.fastmcp import FastMCP  # deferred optional dependency

    tools = tools or ToolRegistry(default_tools())
    server = FastMCP("orchestrakit")

    for tool in tools:
        # Bind each OrchestraKit tool as an MCP tool (single string input -> string output).
        def _make(tool):
            def _fn(input: str) -> str:
                return tools.call(tool.name, input)

            _fn.__name__ = tool.name
            _fn.__doc__ = tool.description
            return _fn

        server.add_tool(_make(tool), name=tool.name, description=tool.description)
    return server


def main() -> None:  # pragma: no cover - requires the optional SDK + a stdio client
    build_server().run(transport="stdio")


if __name__ == "__main__":  # pragma: no cover
    main()
