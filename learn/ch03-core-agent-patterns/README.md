<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 3 — Core Agent Patterns

> **Build step 3 of 15.** Two core patterns together: **ReAct** (reason → act with a tool → observe → repeat) and **Reflection** (verify the answer, retry with feedback on failure). You build a custom tool, drive a task that needs **two tools in sequence**, and add a self-correction loop.

## 1. Learn the theory
Read **Chapter 3** of the book. Every code listing in §3.5 is injected from
[`solution/react_solver.py`](solution/react_solver.py).

## 2. What you build
`ReActAgent`, `ToolRegistry`, and `default_tools` are **given**. In
[`starter/react_solver.py`](starter/react_solver.py) you implement:
- **`knowledge_base`** — a custom `@tool` that looks up a numeric constant.
- **`build_agent(client)`** — register the custom tool alongside the built-ins, wire a `ReActAgent`.
- **`solve_with_reflection(task, …)`** — run ReAct, and on a failed `check` retry with feedback.

Difficulty: **medium/hard**. Deterministic and offline via `ScriptedProvider`.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch03-core-agent-patterns
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch03-core-agent-patterns
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch03-core-agent-patterns
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Complete the three **TODO**s in `starter/react_solver.py`, then run the tests:
```bash
pytest tests        # red until the tool, build_agent, and reflection loop are done
```
The suite checks the custom tool, the registry contents, a **two-tool** ReAct chain in order, and the
three reflection outcomes (accept first try, retry-then-accept, give up).

Run it directly:
```bash
python solution/react_solver.py "Look up the speed of light and multiply it by 2."
```

## 5. If you get stuck
The complete version is [`solution/react_solver.py`](solution/react_solver.py):
```bash
ORK_TARGET=solution pytest tests
```

## 6. Going further
See the book's Exercises 3.5–3.7: add a second custom tool (medium); thread the rejection **reason**
into the retry prompt (medium/hard); build a **tool-grounded verifier** that re-checks the arithmetic (hard).
