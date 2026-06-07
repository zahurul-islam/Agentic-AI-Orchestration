<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 1 — Introduction to Agentic AI

> **Build step 1 of 15.** Build your first *real* agent: a **tool-using loop**. It reasons about which tool to call, acts by calling it, perceives the result, and repeats until it can answer — bounded by a step budget. This is the smallest program that is genuinely an agent (it acts on the world and re-perceives), and it is the seed of the ReAct loop you formalize in Chapter 3.

## 1. Learn the theory
Read **Chapter 1** of the book. Every code listing in §1.5 is injected from
[`solution/first_agent.py`](solution/first_agent.py).

## 2. What you build
The tools (`calc`, `word_count`, `lookup`) and the action protocol (`CALL …` / `FINAL: …`) are
**given**. In [`starter/first_agent.py`](starter/first_agent.py) you implement the four methods that
make `ToolAgent` an agent:
- **`decide(goal, scratchpad)`** — the *policy*: choose the next `Action` (call a tool, or finish).
- **`reason(messages)`** — read the goal + results out of the perceived messages, serialize `decide`.
- **`act(reasoning)`** — execute the command: run the chosen tool, or emit the final answer.
- **`run(goal)`** — the *loop*: perceive → reason → act, feeding each result back, until `FINAL` or budget.

Difficulty: **medium**. No LLM, no external framework — the focus is the agent control flow.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch01-introduction-to-agentic-ai
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch01-introduction-to-agentic-ai
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch01-introduction-to-agentic-ai
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
First confirm your environment works — `pytest tests` runs against the shipped `solution/` and is
**green** out of the box. Then complete the four **TODO**s in `starter/first_agent.py` and run the
tests against *your* code:
```bash
pytest tests                     # runs the reference solution — green out of the box
ORK_TARGET=starter pytest tests  # tests YOUR starter — red until decide / reason / act / run are done
```
The suite drives the loop end to end (a `calc` goal takes two steps — call, then finish), exercises
each tool, checks `act` dispatches tools and survives an unknown one, and checks the step budget
bounds the loop.

Run it directly to watch the transcript:
```bash
python solution/first_agent.py "what is 12 * (3 + 4)?"
# step 1: CALL calc {"expr": "12 * (3 + 4)"}  → observation: 84
# step 2: FINAL: 84                            → answer: 84  (in 2 steps)
```

## 5. If you get stuck
The complete version is [`solution/first_agent.py`](solution/first_agent.py) — it is what plain
`pytest tests` runs (the default target), so you can always compare your starter against it:
```bash
pytest tests                     # the reference solution — green
ORK_TARGET=starter pytest tests  # your starter — red until you finish the TODOs
```

## 6. Going further
Three graded extensions (see the book's Exercises 1.5–1.7): add a `reverse` tool (medium); make the
policy **chain** tools — lookup then word-count (medium/hard); add a **repeated-action** guard so a
stuck policy halts before the budget (hard).
