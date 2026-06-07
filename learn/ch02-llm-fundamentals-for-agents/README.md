<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 2 — LLM Fundamentals for Agents

> **Build step 2 of 15.** The core skill of using an LLM as an agent's policy: getting **reliable structured output from an unreliable model**. You build an assistant that prompts for a tagged shape, parses and validates it, and **repairs** malformed replies with a corrective follow-up — with token/cost accounting and transient-retry resilience from the `LLMClient`.

## 1. Learn the theory
Read **Chapter 2** of the book. Every code listing in §2.5 is injected from
[`solution/llm_assistant.py`](solution/llm_assistant.py).

## 2. What you build
The prompts (`SYSTEM_PROMPT`, `REPAIR_PROMPT`) and value types (`Reply`, `Turn`, `MalformedReply`)
are **given**. In [`starter/llm_assistant.py`](starter/llm_assistant.py) you implement:
- **`parse_reply(text)`** — extract and validate `ANSWER` / `CONFIDENCE`, or raise `MalformedReply`.
- **`ResearchAssistant.ask(question)`** — call the model, parse, and run the **output-repair loop**.

Difficulty: **medium/hard**. Deterministic and offline via `ScriptedProvider`.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch02-llm-fundamentals-for-agents
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch02-llm-fundamentals-for-agents
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch02-llm-fundamentals-for-agents
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Complete the two **TODO**s in `starter/llm_assistant.py`, then run the tests against your work:
```bash
ORK_TARGET=starter pytest tests   # red until parse_reply + ask are done, green once they are
```
(Plain `pytest tests` runs against the reference `solution/` and is green out of the box.)
The suite checks parsing/validation, a well-formed reply, a malformed reply repaired on the second
call, the fallback when repairs run out, token accounting, and a retried transient failure.

Run it directly:
```bash
python solution/llm_assistant.py "what is an agent?"
```

## 5. If you get stuck
The complete version is [`solution/llm_assistant.py`](solution/llm_assistant.py). The tests run against it
by default, so you can confirm a green baseline with:
```bash
pytest tests        # uses solution/ (the default); ORK_TARGET=solution is equivalent
```

## 6. Going further
See the book's Exercises 2.5–2.7: add a `SOURCES:` field (medium); make repairs **targeted** to the
specific contract violation (medium/hard); add a hard **token budget** that halts the repair loop (hard).
