<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 9 — CrewAI Deep Dive

> **Build step 9 of 15.** Build a **role-and-task content crew** on real **CrewAI**: agents with
> clear personas, delegated tasks, and collaborative execution. CrewAI is opinionated and
> task-oriented — often the friendliest framework for beginners.

```
   topic → [writer] draft → [reviewer] notes → [editor] final piece
            (Process.sequential: each task feeds the next)
```

You build the CrewAI assembly in **both** of CrewAI's process models. An offline `ScriptedLLM`
(a CrewAI `BaseLLM`) is provided so the genuine crew runs deterministically with no API key.

## 1. Learn the theory
Read **Chapter 9** of the book. Every listing in §9.5 is injected from
[`solution/content_crew.py`](solution/content_crew.py).

## 2. What you build
`ScriptedLLM` and the `run_*` helpers are **given**. In
[`starter/content_crew.py`](starter/content_crew.py) you implement:
- **`build_content_crew(llms)`** — three `Agent`s (writer/reviewer/editor), three **chained** `Task`s
  (`context=[...]`), and a `Crew(process=Process.sequential)`.
- **`build_hierarchical_crew(llms, manager_llm)`** — the same specialists under a **manager**
  (`Process.hierarchical`) — CrewAI's analogue of the supervisor pattern.

Difficulty: **medium/hard**. Real CrewAI engine; deterministic and offline.

## 3. Set up the environment
CrewAI needs **Python ≤ 3.12**.

**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch09-crewai-deep-dive
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch09-crewai-deep-dive
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch09-crewai-deep-dive
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Complete the two **TODO**s in `starter/content_crew.py`, then:
```bash
pytest tests        # red until both crews are built
```
Tests run the genuine CrewAI engine, made deterministic by the `ScriptedLLM` (no network). They
check: the sequential crew runs to a final piece; the three roles are present; the process is
sequential with chained tasks; the **hierarchical** crew carries a manager over the same specialists;
a hierarchical run produces a piece; and the delegating hierarchical run makes **strictly more**
model calls than the sequential one (the manager's coordination overhead, made executable).

Run it directly:
```bash
python solution/content_crew.py "the future of agentic AI"
```

## 5. If you get stuck
The complete version is [`solution/content_crew.py`](solution/content_crew.py):
```bash
ORK_TARGET=solution pytest tests
```

## 6. Going further
See the book's Exercises 9.6–9.7: attach a **custom CrewAI tool** to the writer (medium/hard);
**instrument and compare** sequential vs hierarchical model-call counts (hard).
