# OrchestraKit · Chapter 11 — Agent Protocols (MCP & A2A)  ·  SOLUTION
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Expose tools over the **Model Context Protocol** using the real MCP SDK.

MCP is how an agent reaches tools that live outside it: a server advertises tools; a client lists
and calls them over a transport. You build a ``FastMCP`` server and register tools on it; the client
plumbing (an in-memory transport, so tests need no subprocess or network) is provided.
"""

from __future__ import annotations

# --- run directly via this chapter's .venv (so `python3 solution/foo.py` just works) -----------
# This chapter uses a real third-party framework that lives in its own .venv. When executed as a
# script we re-exec under that interpreter; if it isn't set up yet we say how. Importing this module
# (the tests do) leaves __name__ != "__main__", so none of this runs during testing.
if __name__ == "__main__":
    import os as _os
    import sys as _sys
    from pathlib import Path as _Path

    _chapter = next((p for p in _Path(__file__).resolve().parents if (p / "requirements.txt").exists()), None)
    if _chapter is not None:
        _vpy = _chapter / ".venv" / "bin" / "python"
        if not _vpy.exists():
            _vpy = _chapter / ".venv" / "Scripts" / "python.exe"  # Windows
        if _vpy.exists():
            if _Path(_sys.executable).resolve() != _vpy.resolve():
                _os.execv(str(_vpy), [str(_vpy), *_sys.argv])  # replace this process with the venv one
        else:
            _sys.exit(
                f"\n[{_chapter.name}] needs its environment first — it uses a real framework.\n"
                f"  Linux/macOS:  cd {_chapter}  &&  ./setup.sh\n"
                f"  Windows:      cd {_chapter}  ;  .\\setup.ps1\n"
                f"Then re-run:    python3 {_Path(__file__).parent.name}/{_Path(__file__).name}\n"
            )
# ----------------------------------------------------------------------------------------------

from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session as _connect


# region server
# A small in-memory knowledge base the server exposes as an MCP *resource*. Tools are actions the
# client *invokes*; resources are data the client *reads* by URI — the two core MCP primitives.
_KB = {
    "mcp": "MCP is a protocol that lets an agent discover and call tools exposed by a server.",
    "a2a": "A2A lets autonomous agents discover one another and exchange tasks over a shared protocol.",
}


def build_server() -> FastMCP:
    """Build an MCP server and register the tools AND resources it advertises to clients."""
    server = FastMCP("orchestrakit")

    @server.tool()
    def add(a: int, b: int) -> int:
        """Add two integers."""
        return a + b

    @server.tool()
    def echo(text: str) -> str:
        """Echo the given text back."""
        return text

    @server.resource("kb://topics")
    def topics() -> str:
        """A static resource: the list of topics this server can explain."""
        return ", ".join(sorted(_KB))

    @server.resource("kb://entry/{topic}")
    def entry(topic: str) -> str:
        """A *templated* resource: read one fact by topic, e.g. ``kb://entry/mcp``."""
        return _KB.get(topic.lower(), f"no entry for {topic!r}")

    return server
# endregion


# region client
async def list_tools(server: FastMCP) -> list[str]:
    """Connect a client to ``server`` and return the names of the advertised tools."""
    async with _connect(server._mcp_server) as client:
        await client.initialize()
        result = await client.list_tools()
        return [tool.name for tool in result.tools]


async def call_tool(server: FastMCP, name: str, arguments: dict) -> str:
    """Connect a client to ``server`` and call tool ``name`` with ``arguments``; return its text."""
    async with _connect(server._mcp_server) as client:
        await client.initialize()
        result = await client.call_tool(name, arguments)
        return result.content[0].text


async def list_resources(server: FastMCP) -> list[str]:
    """Connect a client and return the URIs of the static resources the server advertises."""
    async with _connect(server._mcp_server) as client:
        await client.initialize()
        result = await client.list_resources()
        return [str(r.uri) for r in result.resources]


async def read_resource(server: FastMCP, uri: str) -> str:
    """Connect a client and READ the resource at ``uri`` (e.g. ``kb://entry/mcp``); return its text."""
    async with _connect(server._mcp_server) as client:
        await client.initialize()
        result = await client.read_resource(uri)
        return result.contents[0].text
# endregion


def main() -> None:  # pragma: no cover
    import asyncio

    server = build_server()
    print("tools:    ", asyncio.run(list_tools(server)))
    print("add(24,18):", asyncio.run(call_tool(server, "add", {"a": 24, "b": 18})))
    print("resources:", asyncio.run(list_resources(server)))
    print("kb mcp:   ", asyncio.run(read_resource(server, "kb://entry/mcp")))


if __name__ == "__main__":
    main()
