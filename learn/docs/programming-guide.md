# Programming Guide — the whole build, chapter by chapter

This is the hands-on path through the code. You build **OrchestraKit** (see the
[reference](orchestrakit.md)) incrementally: each chapter has a runnable **starter** you complete and a
reference **solution**, gated by a test suite. By Chapter 15 the pieces compose into a complete,
governed product — an autonomous **Research-to-Report** system.

- [The build loop](#the-build-loop)
- [Starter vs solution: `ORK_TARGET`](#starter-vs-solution-ork_target)
- [Framework chapters need their own environment](#framework-chapters)
- [Chapter map](#chapter-map)
- [The final product](#the-final-product)

## The build loop

For every chapter:

1. **Read** the theory (the book chapter).
2. **Study the tests** in [`chNN-*/tests/`](../) — they are the executable spec.
3. **Implement** the TODOs in that chapter's `starter/`.
4. **`pytest`** until green.
5. **Run the demo** (a console-script) to see it work end to end.

```bash
cd learn
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"                 # offline; no API keys

pytest orchestrakit/tests               # the shared package core — 165 tests, always green
pytest ch01-introduction-to-agentic-ai/tests
hello-agent                             # the chapter's demo
```

## Starter vs solution: `ORK_TARGET`

Each chapter ships a `starter/` (scaffold with TODOs — your red) and a `solution/` (the complete,
tested version). The chapter's `conftest.py` selects which one the tests import, via the `ORK_TARGET`
environment variable, **defaulting to `solution`** so a bare `pytest` is green out of the box:

```bash
pytest tests                            # runs the reference solution (default) — green
ORK_TARGET=starter pytest tests         # runs YOUR starter — red until the TODOs are done
```

## Framework chapters

The shared package and most chapter suites run on Python 3.12–3.14 with just `[dev]`. Chapters 8–11
drive the **real** third-party libraries; install the matching extra (CrewAI and AutoGen cap at
**Python ≤ 3.12**), or use each chapter's `setup.sh` / `setup.ps1`, which builds a ready-to-run
virtualenv from its `requirements.txt`:

| Chapter | Extra | Library |
|---------|-------|---------|
| [8](../ch08-langgraph-deep-dive/) | `pip install -e ".[langgraph]"` | LangGraph |
| [9](../ch09-crewai-deep-dive/) | `pip install -e ".[crewai]"` | CrewAI |
| [10](../ch10-autogen-deep-dive/) | `pip install -e ".[autogen]"` | AutoGen/AG2 |
| [11](../ch11-agent-protocols-mcp-a2a/) | `pip install -e ".[mcp]"` | MCP SDK |

If the extra is absent, the demo transparently falls back to the from-scratch implementation.

## Chapter map

Each row links to the chapter folder (its `README.md` and `starter/`/`solution/`/`tests/`) and names
the OrchestraKit modules you build and the demo you run. Test counts are the green solution suite.

| # | Chapter | You build | Key modules | Demo | Tests |
|---|---------|-----------|-------------|------|------:|
| 1 | [Introduction to Agentic AI](../ch01-introduction-to-agentic-ai/) | `Message`, `Agent` ABC, `EchoAgent`, a tool-using loop | [core/](../orchestrakit/core/) | `hello-agent` | 10 |
| 2 | [LLM Fundamentals for Agents](../ch02-llm-fundamentals-for-agents/) | `LLMClient`, providers (incl. **Gemma 4**), `LLMAgent` | [core/llm.py](../orchestrakit/core/llm.py) | `llm-demo` | 7 |
| 3 | [Core Agent Patterns](../ch03-core-agent-patterns/) | typed/idempotent tools, ReAct, Reflection | [tools/](../orchestrakit/tools/), [patterns/](../orchestrakit/patterns/) | `react-demo` | 6 |
| 4 | [Single-Agent Architecture](../ch04-single-agent-architecture/) | skills + the `LeadAgent` router | [skills/](../orchestrakit/skills/), [agents/lead.py](../orchestrakit/agents/lead.py) | (via the app) | 6 |
| 5 | [Introduction to Subagents](../ch05-introduction-to-subagents/) | `Subagent`, context isolation, `merge_result` | [runtime/subagent.py](../orchestrakit/runtime/subagent.py) | `subagent-demo` | 7 |
| 6 | [Multi-Agent Systems Fundamentals](../ch06-multi-agent-systems-fundamentals/) | `Coordinator`, parallel roles | [runtime/coordinator.py](../orchestrakit/runtime/coordinator.py) | `coordinator-demo` | 5 |
| 7 | [Swarm AI Architecture](../ch07-swarm-ai-architecture/) | `Swarm` + the three-tier escalation framework | [runtime/swarm.py](../orchestrakit/runtime/swarm.py) | `swarm-demo` | 6 |
| 8 | [LangGraph Deep Dive](../ch08-langgraph-deep-dive/) | from-scratch `StateGraph` + LangGraph adapter | [graph/](../orchestrakit/graph/), [multiagent.py](../orchestrakit/multiagent.py) | `graph-demo` | 9 |
| 9 | [CrewAI Deep Dive](../ch09-crewai-deep-dive/) | role crew + CrewAI adapter | [crew/](../orchestrakit/crew/), [engines/crewai_engine.py](../orchestrakit/engines/crewai_engine.py) | `crew-demo` | 6 |
| 10 | [AutoGen Deep Dive](../ch10-autogen-deep-dive/) | group chat + real AutoGen adapter | [conversation/](../orchestrakit/conversation/), [engines/autogen_engine.py](../orchestrakit/engines/autogen_engine.py) | `autogen-demo` | 6 |
| 11 | [Agent Protocols: MCP & A2A](../ch11-agent-protocols-mcp-a2a/) | MCP + A2A servers | [protocols/](../orchestrakit/protocols/) | `protocol-demo` | 6 |
| 12 | [Memory & Context Engineering](../ch12-memory-context-engineering/) | vector store, RAG retriever, short-term memory | [memory/](../orchestrakit/memory/) | `rag-demo` | 7 |
| 13 | [Evaluating Agent Performance](../ch13-evaluating-agent-performance/) | checkpoint-based eval harness | [evals/](../orchestrakit/evals/) | `eval-demo` | 7 |
| 14 | [Production Foundations](../ch14-production-deployment/) | resilience, tracing, job queue | [runtime/recovery.py](../orchestrakit/runtime/recovery.py), [obs/](../orchestrakit/obs/), [runtime/jobs.py](../orchestrakit/runtime/jobs.py) | `ops-demo` | 8 |
| 15 | [Security & Governance](../ch15-security-and-governance/) | policy / approval / audit / kill-switch + the full app | [governance/](../orchestrakit/governance/) | `ship-demo` | 9 |

**Totals:** 165 shared-package tests + 105 chapter tests = **270**. In the base `[dev]` environment 258
pass; the CrewAI (Ch 9) and AutoGen (Ch 10) suites (12 tests) skip until their extras are installed on
Python ≤ 3.12.

## The final product

The chapters converge on the **Research-to-Report** application in
[`learn/apps/research-report/`](../apps/research-report/) — a FastAPI service plus dashboard that plans
research, dispatches specialist agents in parallel, and produces a cited report, governed end to end.
The Docker/nginx deployment lives in [`learn/infra/`](../infra/). Run the whole stack with:

```bash
ship-demo
```

---

Next: the **[OrchestraKit Reference](orchestrakit.md)** for the API, or jump into any
[chapter folder](../) and open its `README.md`.
