<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Learn OrchestraKit by building it — chapter by chapter

This folder **is** OrchestraKit. You build the framework yourself, one book chapter at a time,
test-first, finishing with a complete, governed multi-agent product. The goal of the whole book is
that **you finish comfortable building a multi-agent system from scratch.**

> **The loop, for every chapter N:** read the theory → study the tests → implement in the shared
> package → `pytest` → run the demo → move on.

📖 **Reference documentation** lives in [`docs/`](docs/): the
[OrchestraKit API reference](docs/orchestrakit.md) (architecture + every module) and the
[Programming Guide](docs/programming-guide.md) (the chapter-by-chapter build).

## Layout — one shared package, per-chapter tests

```
Agentic-AI-Orchestration/
├── orchestrakit/           # THE framework — one shared package you grow across all 15 chapters
├── apps/research-report/   # the demo product (FastAPI service + dashboard) — Chapter 15
├── infra/                  # Docker / nginx deployment for the app — Chapters 14–15
├── pyproject.toml          # ONE installable project (deps, demo console-scripts, pytest config)
├── conftest.py             # makes orchestrakit + the app importable in tests
├── docs/                   # reference docs — OrchestraKit API + programming guide
├── README.md               # the project landing page
├── COURSE.md               # you are here
├── ch01-introduction-to-agentic-ai/
│   ├── tests/              # this chapter's tests — your red → green target
│   └── README.md           # theory pointer + what to build + how to run
├── …
└── ch15-security-and-governance/
```

There is **one** `orchestrakit/` package, shared by every chapter — no duplication. Each `chNN-*/`
folder holds only that chapter's tests and a README telling you which modules to build. Every module
in the package is tagged with the chapter that introduces it (`# OrchestraKit · Chapter N — Title`),
so you always know what belongs where.

## Set up once

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # installs the shared orchestrakit package — offline, no keys
```

Then work chapter by chapter:

```bash
pytest orchestrakit/tests                 # the completed package core — always green (no extras)
pytest ch07-swarm-ai-architecture/tests   # one chapter's tests (defaults to the reference solution)
hello-agent                               # any chapter's demo (console-script)
```

### How testing works (reader mode vs. maintainer mode)

There are two kinds of tests, and they behave differently on a fresh clone:

- **`orchestrakit/tests/` — the completed package core.** 146 tests, ~1s, always green with only the
  `[dev]` extra installed (86% line coverage). This is the suite to run to confirm the framework itself
  is healthy.
- **`chNN-*/tests/` — the chapter exercise tests.** Each chapter's `conftest.py` points its tests at
  either the reference `solution/` or your own `starter/`, selected by the `ORK_TARGET` environment
  variable. **The default is `solution`**, so a bare `pytest chNN-*/tests` is green and validates the
  exact code the book's listings are injected from. To get the red → green exercise experience, point
  the tests at the starter you are filling in:

  ```bash
  pytest ch07-swarm-ai-architecture/tests                 # reference solution — green
  ORK_TARGET=starter pytest ch07-swarm-ai-architecture/tests   # YOUR work-in-progress — red until you finish
  ```

  The `starter/` files ship with deliberate `NotImplementedError` TODOs, so running the chapter suites
  in `starter` mode is *expected* to fail until you complete the exercises — that is the point.

The framework chapters (4, 6–11) drive the real third-party libraries, so their suites need the
matching extra installed and, for CrewAI/AutoGen, Python ≤ 3.12; each chapter folder ships
`setup.sh`/`setup.ps1` that builds a ready-to-run virtualenv. Running every chapter green from one
environment therefore means a single Python 3.12 venv with `pip install -e ".[dev,langgraph,crewai,autogen,mcp]"`.
See **Appendix A — Reproducibility** for the exact version matrix and the full-suite command.

## Demos run on the REAL libraries

We always use the original library for a demo. The framework chapters drive the genuine third-party
package once you install its extra; determinism comes from OrchestraKit's scripted providers and
in-memory backends, not from re-implementing the framework. The package's own from-scratch primitives
(patterns, protocols, governance) remain the book's teaching reference and are what `orchestrakit/tests`
exercises offline:

```bash
pip install -e ".[langgraph]"   # ch8  — graph-demo on real LangGraph
pip install -e ".[crewai]"      # ch9  — crew-demo on real CrewAI      (Python <=3.12)
pip install -e ".[autogen]"     # ch10 — autogen-demo on real AutoGen  (Python <=3.12)
pip install -e ".[mcp]"         # ch11 — protocol-demo on the real MCP SDK
```

If an extra isn't installed, that demo falls back to OrchestraKit's from-scratch version with a clear
note, so everything still runs offline.

## Use a real, FREE model: Gemma 4

From Chapter 2 on, the demos default to **Gemma 4** (Google's open model) via
[Ollama](https://ollama.com) — no API key, no cost, nothing leaves your machine:

```bash
brew install ollama        # or see ollama.com
ollama pull gemma4          # the default E4B variant (or gemma4:e2b / :26b / :31b)
ollama serve
```

```python
from orchestrakit import build_gemma_client
client = build_gemma_client()   # local Gemma 4; deterministic echo fallback if no server is running
```

`build_gemma_client(model=..., base_url=...)` also points at any Ollama tag, LM Studio, vLLM, or a
hosted OpenAI-compatible API. With no server running it falls back to the offline echo provider, so
tests and your first run always work with nothing installed.

## Chapter index

| # | Folder | Book theory | You build | Demo |
|---|--------|-------------|-----------|------|
| 1 | `ch01-introduction-to-agentic-ai` | Introduction to Agentic AI | `Message`, `Agent` ABC, `EchoAgent` | `hello-agent` |
| 2 | `ch02-llm-fundamentals-for-agents` | LLM Fundamentals | `LLMClient`, providers (incl. **Gemma 4**), `LLMAgent` | `llm-demo` |
| 3 | `ch03-core-agent-patterns` | Core Agent Patterns | tools (typed, idempotent), ReAct, Reflection | `react-demo` |
| 4 | `ch04-single-agent-architecture` | Single-Agent Architecture | skills + the `LeadAgent` router | (via the app) |
| 5 | `ch05-introduction-to-subagents` | Subagents | `Subagent`, `merge_result`, context isolation | `subagent-demo` |
| 6 | `ch06-multi-agent-systems-fundamentals` | Multi-Agent Systems | `Coordinator`, parallel roles | `coordinator-demo` |
| 7 | `ch07-swarm-ai-architecture` | Swarm AI | `Swarm`, three-tier decision framework | `swarm-demo` |
| 8 | `ch08-langgraph-deep-dive` | LangGraph | from-scratch `StateGraph` + **real LangGraph** adapter | `graph-demo` |
| 9 | `ch09-crewai-deep-dive` | CrewAI | role-playing crew + **real CrewAI** adapter | `crew-demo` |
| 10 | `ch10-autogen-deep-dive` | AutoGen | group chat + **real AutoGen** adapter | `autogen-demo` |
| 11 | `ch11-agent-protocols-mcp-a2a` | Agent Protocols | MCP + A2A servers (+ **real MCP SDK**) | `protocol-demo` |
| 12 | `ch12-memory-context-engineering` | Memory & Context | vector store, RAG retriever | `rag-demo` |
| 13 | `ch13-evaluating-agent-performance` | Evaluation | checkpoint eval harness | `eval-demo` |
| 14 | `ch14-production-deployment` | Production Foundations | resilience, tracing, job queue | `ops-demo` |
| 15 | `ch15-security-and-governance` | Security & Governance | control plane + the full app + `infra/` | `ship-demo` |

## For maintainers

The package `orchestrakit/` is the source of truth. After changing it, run
`python _build_chapters.py` to regenerate each chapter's README (the "what you build" list is
derived from the `# OrchestraKit · Chapter N` banners). Tests live with their chapter under
`chNN-*/tests/`.

---

Copyright © 2026 **Mohammad Zahurul Islam** &lt;islam.zahurul@gmail.com&gt;. All rights reserved. See
[`LICENSE`](LICENSE).
