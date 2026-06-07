# OrchestraKit Documentation

Reference documentation for **OrchestraKit**, the from-scratch multi-agent orchestration framework
built across the 15 chapters of *Agentic AI Orchestration: Building Multi-Agent Systems from Scratch*.

This `docs/` folder documents the **code**. The book's prose teaches the *why* and the theory; these
documents are the *what* and *where* — the package map, the public API, and the chapter-by-chapter
build journey — so you can navigate and use the code on its own.

## Start here

| If you want to… | Read |
|------------------|------|
| Understand the framework's architecture and every module | **[OrchestraKit Reference](orchestrakit.md)** |
| Follow the hands-on build, chapter by chapter | **[Programming Guide](programming-guide.md)** |
| Just run something | [Quick start](#quick-start) below, then any chapter's `README.md` |
| See the course overview | [`learn/README.md`](../README.md) |

## Quick start

Everything runs **offline and deterministically** by default (a scripted/echo LLM backend) — no API
keys, no network.

```bash
cd learn
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

pytest orchestrakit/tests          # 165 package tests, always green, fully offline
hello-agent                        # Chapter 1's demo (any chapter ships a console-script demo)
```

The framework package lives in [`learn/orchestrakit/`](../orchestrakit/); each chapter's exercises and
tests live in [`learn/chNN-*/`](../). See the [Programming Guide](programming-guide.md) for the full
chapter map and the [OrchestraKit Reference](orchestrakit.md) for the API.

## Two layers, one package

OrchestraKit is **one installable package grown across 15 chapters** — there is no per-chapter
duplication. Every source file is tagged with the chapter that introduces it
(`# OrchestraKit · Chapter N — Title`). The framework deliberately ships **two implementations** of
each third-party framework it teaches:

- a **from-scratch** implementation (the teaching reference, exercised by the offline tests) — e.g.
  [`graph/`](../orchestrakit/graph/) (a `StateGraph` like LangGraph), [`crew/`](../orchestrakit/crew/)
  (a role crew like CrewAI), [`conversation/`](../orchestrakit/conversation/) (a group chat like
  AutoGen);
- a thin **adapter** onto the **real** third-party library, selected at runtime through the
  [`engines/`](../orchestrakit/engines/) abstraction when its extra is installed.

That dual-track design is the heart of the book: you learn each framework by *building* a minimal one,
then see the same shape on the production library.

## License

Copyright © 2026 Mohammad Zahurul Islam. See [`LICENSE`](../../LICENSE).
