# OrchestraKit — build a multi-agent system, one chapter at a time

This repository is the **companion code** for the book
**_Agentic AI Orchestration: Building Multi-Agent Systems from Scratch_** by Mohammad Zahurul Islam.

The book is the text; this repo is the code. By the end you can **build a multi-agent system
yourself** — because you build one here, from scratch, test-first, across 15 chapters. You construct
**OrchestraKit**, a multi-agent **orchestration framework**, and finish with a complete, governed
product: an autonomous **Research-to-Report** system that plans research, dispatches specialist agents
in parallel, and produces a cited report with a live dashboard.

Everything runs **offline and deterministically** by default (an echo/scripted LLM backend), so the
tests and demos work with **no API keys and no network**. When you want a real model, the default is
the **free Gemma 4** (Google, Apache-2.0 open weights) running locally via
[Ollama](https://ollama.com).

## Documentation

- 📘 **[OrchestraKit API Reference](docs/orchestrakit.md)** — architecture + every module.
- 🛠️ **[Programming Guide](docs/programming-guide.md)** — the chapter-by-chapter build.
- 📂 **[Course guide](COURSE.md)** — the detailed, build-it-yourself walkthrough.
- ✅ **[Selected Solutions (PDF)](Agentic-AI-Orchestration-Solutions.pdf)** — worked answers to every chapter exercise.

## How the repository is organized

```
Agentic-AI-Orchestration/
├── orchestrakit/                       # the shared framework package (grown across 15 chapters)
├── apps/research-report/               # the demo product (FastAPI service + dashboard) — Chapter 15
├── infra/                              # Docker / nginx deployment for the app — Chapters 14–15
├── docs/                               # reference docs (API + programming guide)
├── ch01-introduction-to-agentic-ai/    # each chapter: starter / solution / tests + README
├── …
├── ch15-security-and-governance/
├── conftest.py                         # makes orchestrakit + the app importable in tests
├── pyproject.toml                      # the installable project (deps, console-scripts, pytest)
├── COURSE.md                           # the detailed course guide
├── README.md                           # you are here
└── LICENSE
```

There is **one shared `orchestrakit/` package** at the repo root, grown across the 15 chapters — no
top-level package and no per-chapter duplication. Each `chNN-*/` folder holds only that
chapter's tests and a README pointing at the modules to build. Every source file is tagged with the
chapter that introduces it (`# OrchestraKit · Chapter N — Title`). The framework demos run on the
**real** third-party libraries (LangGraph, CrewAI, AutoGen, the MCP SDK); the from-scratch
implementations remain in the package as the teaching reference and are what the offline tests
exercise.

## Chapter → what you build

| # | Chapter | You build | Demo |
|---|---------|-----------|------|
| 1 | Introduction to Agentic AI | `Message`, `Agent` ABC, `EchoAgent` | `hello-agent` |
| 2 | LLM Fundamentals for Agents | `LLMClient`, providers (incl. **Gemma 4**), `LLMAgent` | `llm-demo` |
| 3 | Core Agent Patterns | tools (typed, idempotent), ReAct, Reflection | `react-demo` |
| 4 | Single-Agent Architecture | skills + the `LeadAgent` router | (via the app) |
| 5 | Introduction to Subagents | `Subagent`, context isolation, result merge | `subagent-demo` |
| 6 | Multi-Agent Systems Fundamentals | `Coordinator`, parallel roles | `coordinator-demo` |
| 7 | Swarm AI Architecture | `Swarm`, the three-tier decision framework | `swarm-demo` |
| 8 | LangGraph Deep Dive | from-scratch `StateGraph` + LangGraph adapter | `graph-demo` |
| 9 | CrewAI Deep Dive | role-playing crew + CrewAI adapter | `crew-demo` |
| 10 | AutoGen Deep Dive | group chat (from scratch) + **real AutoGen** adapter | `autogen-demo` |
| 11 | Agent Protocols: MCP & A2A | MCP + A2A servers | `protocol-demo` |
| 12 | Memory & Context Engineering | vector store, RAG retriever, short-term memory | `rag-demo` |
| 13 | Evaluating Agent Performance | checkpoint-based eval harness | `eval-demo` |
| 14 | Production Foundations | resilience, tracing, job queue | `ops-demo` |
| 15 | Security & Governance | policy/approval/audit/kill-switch + **the full app** | `ship-demo` |

## Quick start

Install the package once from the repo root, then work chapter by chapter:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"                          # offline; no API keys needed

pytest orchestrakit/tests                        # the package core — 165 tests, no network, always green
pytest ch01-introduction-to-agentic-ai/tests     # one chapter (defaults to the solution → green)
hello-agent                                      # any chapter's demo (console-script)
ship-demo                                         # Chapter 15: the full stack, end to end
```

The chapter tests default to the reference solution (`pytest tests` is green); set
`ORK_TARGET=starter` for the red → green exercise path. To run a framework chapter's demo on the
**real** library, install its extra: `".[langgraph]"` (ch8), `".[crewai]"` (ch9), `".[autogen]"`
(ch10), `".[mcp]"` (ch11). CrewAI and AutoGen cap at Python ≤ 3.12.

## Use the free Gemma 4 model (optional)

From Chapter 2 on, `build_gemma_client()` talks to a local **Gemma 4** via Ollama — free, offline, no
key:

```bash
brew install ollama         # or see ollama.com
ollama pull gemma4          # the default E4B variant
ollama serve
```

```python
from orchestrakit import build_gemma_client
client = build_gemma_client()      # local Gemma 4; falls back to deterministic echo if no server
```

With no model server running it transparently falls back to the offline echo provider — so tests and
your first run always work with nothing installed. Repoint it at any OpenAI-compatible endpoint
(LM Studio, vLLM, a hosted API) with `build_gemma_client(model=..., base_url=...)`.

## License & copyright

Copyright © 2026 **Mohammad Zahurul Islam** &lt;islam.zahurul@gmail.com&gt;. **All rights reserved.**

This repository — the OrchestraKit framework and the Research-to-Report app — is the original work of
the author. The book *Agentic AI Orchestration* is sold separately. No part may be reproduced or
distributed without prior written permission, except brief quotations in reviews. See
[`LICENSE`](LICENSE). For licensing inquiries: islam.zahurul@gmail.com.
