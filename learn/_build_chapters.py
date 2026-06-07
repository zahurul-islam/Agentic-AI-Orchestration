# OrchestraKit · Learning track — per-chapter README generator
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Regenerate each chapter's README.md from the shared package.

The package `learn/orchestrakit/` is the single shared source of truth; every module carries a
`# OrchestraKit · Chapter N` banner, so we can list what each chapter introduces deterministically.
Each `learn/chNN-<slug>/` holds only that chapter's tests + this generated README — there is no
per-chapter copy of the package. This script only (re)writes the chapter READMEs; it never touches
the package, the tests, or the app.

Run:  python learn/_build_chapters.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

LEARN = Path(__file__).resolve().parent
SRC_PKG = LEARN / "orchestrakit"

TITLES = {1: "Introduction to Agentic AI", 2: "LLM Fundamentals for Agents", 3: "Core Agent Patterns",
4: "Single-Agent Architecture", 5: "Introduction to Subagents", 6: "Multi-Agent Systems Fundamentals",
7: "Swarm AI Architecture", 8: "LangGraph Deep Dive", 9: "CrewAI Deep Dive", 10: "AutoGen Deep Dive",
11: "Agent Protocols: MCP & A2A", 12: "Memory & Context Engineering", 13: "Evaluating Agent Performance",
14: "Production Foundations", 15: "Security & Governance"}
SLUGS = {1: "introduction-to-agentic-ai", 2: "llm-fundamentals-for-agents", 3: "core-agent-patterns",
4: "single-agent-architecture", 5: "introduction-to-subagents", 6: "multi-agent-systems-fundamentals",
7: "swarm-ai-architecture", 8: "langgraph-deep-dive", 9: "crewai-deep-dive", 10: "autogen-deep-dive",
11: "agent-protocols-mcp-a2a", 12: "memory-context-engineering", 13: "evaluating-agent-performance",
14: "production-deployment", 15: "security-and-governance"}
DEMO = {1: "hello-agent", 2: "llm-demo", 3: "react-demo", 5: "subagent-demo", 6: "coordinator-demo",
7: "swarm-demo", 8: "graph-demo", 9: "crew-demo", 10: "autogen-demo", 11: "protocol-demo",
12: "rag-demo", 13: "eval-demo", 14: "ops-demo", 15: "ship-demo"}
# chapters whose demo runs a REAL third-party library (extra -> note)
REAL_LIB = {8: ("langgraph", "LangGraph"), 9: ("crewai", "CrewAI"),
            10: ("autogen", "AutoGen / AG2"), 11: ("mcp", "the official MCP SDK")}

BANNER = re.compile(r"#\s*OrchestraKit\s*·\s*Chapters?\s*(\d+)")


def slug(n: int) -> str:
    return f"ch{n:02d}-{SLUGS[n]}"


def module_chapter(path: Path) -> int | None:
    head = path.read_text().splitlines()[0:1]
    if not head:
        return None
    m = BANNER.search(head[0])
    return int(m.group(1)) if m else None


def collect() -> dict[int, list[Path]]:
    by: dict[int, list[Path]] = {n: [] for n in range(1, 16)}
    for p in sorted(SRC_PKG.rglob("*.py")):
        if p.name == "__init__.py":
            continue
        c = module_chapter(p)
        if c is None:
            print("  WARN no banner:", p.relative_to(LEARN)); continue
        by[c].append(p)
    return by


def chapter_tests(n: int) -> list[str]:
    d = LEARN / slug(n) / "tests"
    return sorted(p.stem for p in d.glob("test_*.py")) if d.exists() else []


def write_readme(n: int, mods_new: list[Path]) -> None:
    demo = DEMO.get(n)
    new_files = "\n".join(f"- `orchestrakit/{p.relative_to(SRC_PKG)}`" for p in mods_new) \
        or "- (no new modules — this chapter is integrative)"
    tests = chapter_tests(n)
    tline = ", ".join(f"`{t}.py`" for t in tests) or "(exercised by earlier chapters)"
    prev = max(1, n - 1)

    real = REAL_LIB.get(n)
    real_block = ""
    demo_block = ""
    if demo:
        demo_block = f"\n3. **Run this chapter's demo:**\n\n   ```bash\n   {demo}\n   ```\n"
        if real:
            extra, libname = real
            demo_block += (f"\n   `{demo}` runs on **real {libname}** — install it with "
                           f"`pip install -e \".[{extra}]\"` (from `learn/`). Without it, the demo "
                           f"falls back to OrchestraKit's from-scratch implementation, which is what "
                           f"the offline tests exercise.\n")

    if n == 15:
        forward = ("You have assembled the **complete** OrchestraKit: every module, the "
                   "Research-to-Report app (`../apps/`), and the deployment config (`infra/`). "
                   "`ship-demo` runs the whole stack end to end.")
    else:
        forward = (f"Chapter {n + 1} adds the next modules to the same shared package — continue "
                   f"with [`../{slug(n + 1)}`](../{slug(n + 1)}).")

    txt = f"""<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter {n} — {TITLES[n]}

> **Build step {n} of 15.** The framework lives in the shared package [`../orchestrakit/`](../orchestrakit)
> (one copy for the whole course). This folder holds **this chapter's tests** — your red→green target —
> and points you at the modules to build.

## 1. Learn the theory
Read **Chapter {n}** of the book first:
[`../../docs/chapters/{slug(n)}.md`](../../docs/chapters/{slug(n)}.md). It explains *why* before the
code shows *how*.

## 2. What you build in this chapter
New module(s) added to the shared `orchestrakit` package (on top of chapters 1..{prev}):

{new_files}

Tests that specify them — your red→green target: {tline}

## Set up once (from `learn/`)
```bash
cd learn && python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # installs the shared orchestrakit package, offline
```
Then, for this chapter:
```bash
pytest {slug(n)}/tests           # run just this chapter's tests
```
{demo_block}
### Use the free Gemma 4 model (optional)
From Chapter 2 on, `build_gemma_client()` talks to a local **Gemma 4** via [Ollama](https://ollama.com)
— free, offline, no key (`ollama pull gemma4 && ollama serve`). With no server running it falls back
to a deterministic echo provider, so tests and demos always work.

## 3. Build it yourself (TDD)
The tests in `tests/` are the executable spec. Implement each new module from its test before reading
the reference in [`../orchestrakit/`](../orchestrakit). Re-run `pytest {slug(n)}/tests` until green.

## 4. Where this fits
{forward} See [`../README.md`](../README.md) for the whole journey.
"""
    (LEARN / slug(n) / "README.md").write_text(txt)


def main() -> int:
    if not SRC_PKG.exists():
        print(f"ERROR: shared package not found at {SRC_PKG}", file=sys.stderr)
        return 1
    by = collect()
    for n in range(1, 16):
        write_readme(n, by[n])
        print(f"{slug(n)}: README written ({len(by[n])} new modules, {len(chapter_tests(n))} test files)")
    print("done — chapter READMEs regenerated from the shared package.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
