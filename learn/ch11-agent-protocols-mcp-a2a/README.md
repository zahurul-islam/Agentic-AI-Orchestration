<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 11 — Agent Protocols (MCP & A2A)

> **Build step 11 of 15.** Expose **both MCP primitives** over the real **Model Context Protocol**: **tools** (actions a client invokes) and **resources** (data a client reads by URI, including a *templated* resource). You build the `FastMCP` server and the resource-client functions; the tool-client plumbing (in-memory transport, no subprocess/network) is provided.

## 1. Learn the theory
Read **Chapter 11** of the book. Every code listing in §11.5 is injected from
[`solution/mcp_service.py`](solution/mcp_service.py).

## 2. What you build
The tool-client plumbing (`list_tools`, `call_tool`) is **given**. In
[`starter/mcp_service.py`](starter/mcp_service.py) you implement:
- **`build_server()`** — register the `add`/`echo` **tools** AND the `kb://topics` and templated
  `kb://entry/{topic}` **resources**.
- **`list_resources` / `read_resource`** — the client side for resources (mirror the tool plumbing).

Difficulty: **medium/hard**. Real MCP SDK over an in-memory transport.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

> **This chapter needs its own `.venv`.** It uses the real `mcp` SDK, which the repo-root `.venv`
> does not install — running the tests under the root interpreter fails at collection with
> `ModuleNotFoundError: No module named 'mcp'`. Always set up and use this chapter's local `.venv`.

Linux / macOS:
```bash
cd learn/ch11-agent-protocols-mcp-a2a
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch11-agent-protocols-mcp-a2a
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch11-agent-protocols-mcp-a2a
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Complete the **TODO**s in `starter/mcp_service.py`, then run the tests:
```bash
pytest tests        # red until the server + resource client are built
```
The suite checks the server advertises its tools and a client calls one, and that the server
advertises a resource and a client reads both the static and the templated resource — all over the
genuine MCP round-trip.

Run it directly:
```bash
python solution/mcp_service.py
```

## 5. If you get stuck
The complete version is [`solution/mcp_service.py`](solution/mcp_service.py):
```bash
ORK_TARGET=solution pytest tests
```

## 6. Going further
See the book's Exercises 11.5–11.8: add a `word_count` tool (medium); add a tool that reads the same
KB as the resources (medium/hard); wrap the MCP server behind an **A2A-style `send_task`** so a
delegated task is fulfilled by an MCP tool call (hard).
