<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 6 — Multi-Agent Systems Fundamentals

> **Build step 6 of 15.** Build a **parallel multi-agent team** on real **LangGraph**: decompose a
> topic across analyst specialists that run concurrently, then aggregate their findings. This is the
> simplest multi-agent shape — fan-out and fan-in — before the supervisor (ch8) and swarm (ch7).

```
              ┌─▶ overview ─┐
    dispatch ─┼─▶ risks   ──┼─▶ aggregate ─▶ report
              └─▶ outlook ──┘
   (analysts run in parallel; all write the reduced `results` channel)
```

OrchestraKit supplies the LLM client; **you build the nodes and the LangGraph wiring** — a
data-driven team that fans out to however many specialists you give it.

## 1. Learn the theory
Read **Chapter 6** of the book. Every listing in §6.5 is injected from
[`solution/research_team.py`](solution/research_team.py).

## 2. What you build
`ANGLES` and `run_team` are **given**. In [`starter/research_team.py`](starter/research_team.py) you implement:
- **`TeamState.results`** — a **reduced** channel (`Annotated[list, operator.add]`); parallel analysts
  all write it, so it must merge, not overwrite.
- **`make_analyst`** — a specialist node writing one `(role, finding)` tuple.
- **`make_aggregator`** — the fan-in node that synthesizes findings (sorted by role for stability).
- **`build_research_team(client)`** — fan-out to each analyst (parallel), fan-in to `aggregate`.

Difficulty: **medium/hard**. Real LangGraph runtime; deterministic and offline.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch06-multi-agent-systems-fundamentals
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch06-multi-agent-systems-fundamentals
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch06-multi-agent-systems-fundamentals
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Work **TODO 1 → 4** in `starter/research_team.py`, then:
```bash
ORK_TARGET=starter pytest tests   # red until the TODOs are done
```
Tests run on the genuine LangGraph runtime (offline via EchoProvider). They check: all analysts fan
out and report back; `results` carries the `operator.add` reducer; the team **scales to five
analysts**; the report's sections are in stable role order; and the graph has `dispatch`, the
analysts, and `aggregate`.

Run it directly:
```bash
python solution/research_team.py "the economics of fusion power"
```

## 5. If you get stuck
The complete version is [`solution/research_team.py`](solution/research_team.py); it is the default target, so plain `pytest tests` runs it green:
```bash
ORK_TARGET=solution pytest tests   # (or just: pytest tests) — green
```

## 6. Going further
See the book's Exercises 6.4–6.7: make the aggregator skip empty findings (medium); add a dynamic
**decompose** step so the roster adapts to the topic (medium/hard); add a **per-worker timeout** (hard).
