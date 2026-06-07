<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 10 — AutoGen Deep Dive

> **Build step 10 of 15.** Build a **conversation-centered debate** on real **AutoGen (AG2)**:
> agents reason by talking to each other. AutoGen shines when agent-to-agent dialogue is the design
> pattern, rather than graph orchestration.

```
   question → [proposer] propose → [critic] critique → [resolver] resolve → TERMINATE
              (GroupChat, round-robin; stops early on consensus, max_round is the backstop)
```

You build the AutoGen orchestration — the `GroupChat` and a `GroupChatManager` with an
**early-termination** condition. An offline debater factory (scripted replies via `register_reply`)
is provided so the genuine GroupChat runs deterministically with no API key.

## 1. Learn the theory
Read **Chapter 10** of the book. Every listing in §10.5 is injected from
[`solution/debate.py`](solution/debate.py).

## 2. What you build
The `make_debater` factory and `run_debate` are **given**. In
[`starter/debate.py`](starter/debate.py) you implement:
- **`build_debate(debaters)`** — a round-robin `GroupChat` wrapped in a `GroupChatManager` whose
  **`is_termination_msg`** ends the chat as soon as a message signals consensus (`max_round` is the
  safety bound).

Difficulty: **medium/hard**. Real AG2 GroupChat; deterministic and offline.

## 3. Set up the environment
AG2 needs **Python ≤ 3.12**. (The package is `ag2`; it imports as `autogen`.)

**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch10-autogen-deep-dive
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch10-autogen-deep-dive
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch10-autogen-deep-dive
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Complete the **TODO** in `starter/debate.py`, then point the tests at it:
```bash
ORK_TARGET=starter pytest tests   # red until the GroupChat + termination condition are built
```
Bare `pytest tests` runs the reference solution and is green.
Tests run the genuine AG2 GroupChat, made deterministic by scripted replies (no network). They
check: the debate runs propose → critique → resolve in order; the three roles are present; speaker
selection is round-robin; it **terminates early on consensus**; and it **runs past one round** when
no consensus is reached.

Run it directly:
```bash
python solution/debate.py "should we migrate to a microservice architecture?"
```

## 5. If you get stuck
The complete version is [`solution/debate.py`](solution/debate.py), which the tests run by default:
```bash
pytest tests   # the reference solution — green
```

## 6. Going further
See the book's Exercises 10.4–10.6: swap in an **adjacency-pair** speaker policy (medium); split
**dynamic vs budget** termination (medium); replace the keyword terminator with a **structured JSON
verdict** that resists false positives (hard).
