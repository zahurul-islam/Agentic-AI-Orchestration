# OrchestraKit · Chapter 11 — Agent Protocols (MCP & A2A)  ·  STARTER
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Expose tools over the real **Model Context Protocol** — your turn.

    cd learn/ch11-agent-protocols-mcp-a2a
    python3.13 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    pytest tests        # red until done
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


# A small knowledge base the server exposes as MCP *resources* (data the client READS by URI),
# alongside its *tools* (actions the client INVOKES) — the two core MCP primitives.
_KB = {
    "mcp": "MCP is a protocol that lets an agent discover and call tools exposed by a server.",
    "a2a": "A2A lets autonomous agents discover one another and exchange tasks over a shared protocol.",
}


# ── TODO 1 · Build the MCP server: register TOOLS and RESOURCES ────────────────────────────────
def build_server() -> FastMCP:
    """Create a ``FastMCP("orchestrakit")`` server and register:

    Tools (``@server.tool()``; FastMCP infers the schema from type hints):
      - ``add(a: int, b: int) -> int``   (returns a + b)
      - ``echo(text: str) -> str``       (returns text)

    Resources (``@server.resource(uri)``; the function returns the resource's text):
      - ``@server.resource("kb://topics")`` → return ``", ".join(sorted(_KB))``
      - ``@server.resource("kb://entry/{topic}")`` → a *templated* resource taking ``topic: str``,
        returning ``_KB.get(topic.lower(), f"no entry for {topic!r}")``

    Then return the server.
    """
    server = FastMCP("orchestrakit")
    # TODO 1: register the two tools and the two resources, then return `server`
    raise NotImplementedError("build_server: register the add/echo tools and the kb:// resources")


# --- provided: the MCP client plumbing for TOOLS (in-memory transport — no subprocess/network) ---
async def list_tools(server: FastMCP) -> list[str]:
    async with _connect(server._mcp_server) as client:
        await client.initialize()
        result = await client.list_tools()
        return [tool.name for tool in result.tools]


async def call_tool(server: FastMCP, name: str, arguments: dict) -> str:
    async with _connect(server._mcp_server) as client:
        await client.initialize()
        result = await client.call_tool(name, arguments)
        return result.content[0].text


# ── TODO 2 · The client plumbing for RESOURCES ─────────────────────────────────────────────────
async def list_resources(server: FastMCP) -> list[str]:
    """Connect a client and return the resource URIs the server advertises.

    Mirror `list_tools`, but call ``client.list_resources()`` and return
    ``[str(r.uri) for r in result.resources]``.
    """
    raise NotImplementedError("list_resources: connect and return [str(r.uri) for r in ...]")


async def read_resource(server: FastMCP, uri: str) -> str:
    """Connect a client and READ the resource at ``uri``; return its text.

    Mirror `call_tool`, but call ``result = await client.read_resource(uri)`` and return
    ``result.contents[0].text``.
    """
    raise NotImplementedError("read_resource: connect and return result.contents[0].text")


def main() -> None:  # pragma: no cover
    import asyncio

    server = build_server()
    print("tools:", asyncio.run(list_tools(server)))


if __name__ == "__main__":
    main()
