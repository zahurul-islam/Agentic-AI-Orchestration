<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 5 — Introduction to Subagents

> **Build step 5 of 15.** Build **delegation with context isolation and merging**: a lead fans several subtasks out to isolated subagents (each its own agent + client + token accounting — a separate cost meter, not an enforced ceiling), then merges only a *compact note* of each result back. The token-heavy work stays isolated; the lead's context grows by a sentence, not a transcript.

## 1. Learn the theory
Read **Chapter 5** of the book. Every code listing in §5.5 is injected from
[`solution/delegate.py`](solution/delegate.py).

## 2. What you build
`Subagent` (the isolation wrapper) and `merge_result` are **given**. In
[`starter/delegate.py`](starter/delegate.py) you implement:
- **`build_subagent(name, client)`** — wrap an `LLMAgent` worker in a `Subagent`.
- **`clip(text, limit)`** — the compressor that keeps merged notes small.
- **`run_team(subtasks, …)`** — delegate each subtask to an isolated subagent, merge each result.

Difficulty: **medium/hard**. Deterministic and offline via `ScriptedProvider`.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch05-introduction-to-subagents
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch05-introduction-to-subagents
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch05-introduction-to-subagents
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Complete the three **TODO**s in `starter/delegate.py`, then run the tests:
```bash
pytest tests        # red until build_subagent, clip, and run_team are done
```
The suite checks isolation (each subagent's own cost meter), that the team merges one tagged note per
subtask, that **isolation keeps subagent cost out of the lead context**, and that compression bounds
each note.

Run it directly:
```bash
python solution/delegate.py "agentic AI"
```

## 5. If you get stuck
The complete version is [`solution/delegate.py`](solution/delegate.py):
```bash
ORK_TARGET=solution pytest tests
```

## 6. Going further
See the book's Exercises 5.6–5.7: make `run_team` **fault-tolerant** so one bad subagent can't sink
the run (medium/hard); add a **lead context budget** that compresses or drops to stay under a ceiling (hard).
