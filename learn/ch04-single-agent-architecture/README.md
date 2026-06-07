<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 4 — Single-Agent Architecture

> **Build step 4 of 15.** Build a **stateful, multi-tool single agent** on real **LangGraph** — a
> research agent whose decision *routes* to one of **two** tool nodes (search and a calculator),
> accumulating observations as working memory, bounded by a step budget. One policy, a state
> channel, a fan-out to typed tools — the essence of single-agent architecture.

```
   query
     │
     ▼
   agent ──(SEARCH: q)──▶ search ─┐
         ──(CALC: expr)──▶ calc  ─┤──▶ (observations += result) ──▶ agent
     ▲                            │
     └────────────────────────────┘
     │
     └──(ANSWER | step budget reached)──▶ END
```

OrchestraKit supplies the LLM client and the (offline) search corpus; **you write the LangGraph
control flow** — the multi-way router, the calculator tool node, and the agent↔tools loop.

## 1. Learn the theory
Read **Chapter 4** of the book. Every code listing in §4.5 is injected from
[`solution/research_agent.py`](solution/research_agent.py).

## 2. What you build
`ResearchAgentState`, `make_agent`, and `make_search` are **given**. In
[`starter/research_agent.py`](starter/research_agent.py) you implement:
- **`route_agent(state)`** — the multi-way router: `search` / `calc` / `end`, budget-bounded.
- **`make_calc()`** — the calculator tool node (safe arithmetic into working memory).
- **`build_research_agent(client)`** — wire the agent + both tools into a compiled loop.

Difficulty: **medium/hard**. Real LangGraph runtime; deterministic and offline via `ScriptedProvider`.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch04-single-agent-architecture
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch04-single-agent-architecture
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch04-single-agent-architecture
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Work **TODO 1 → 3** in `starter/research_agent.py`, then:
```bash
ORK_TARGET=starter pytest tests   # tests YOUR starter — red until the TODOs are done
```
Tests are deterministic and offline (a `ScriptedProvider` drives the agent; the search corpus is a
stub) but run on the genuine LangGraph runtime. They check: the agent uses **both** tools then
answers; the router sends each verb to its tool; the calculator computes into working memory; the
step budget bounds an agent that never stops; `observations` carries the `operator.add` reducer; and
the graph has the `agent`, `search`, and `calc` nodes.

Run it directly:
```bash
python solution/research_agent.py "how do langgraph agents work, and what is 24*7?"
```

## 6. Going further
See the book's Exercises 4.5–4.7: add a **third** tool node (medium); make a tool **fail and recover**
within the budget (medium/hard); add LangGraph **checkpointing** so a second turn resumes state (hard).

## 5. If you get stuck
The complete version is [`solution/research_agent.py`](solution/research_agent.py):
```bash
ORK_TARGET=solution pytest ch04-single-agent-architecture/tests
```
