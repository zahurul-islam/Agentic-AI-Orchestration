<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 13 — Evaluating Agent Performance

> **Build step 13 of 15.** Build **evaluation** that mixes rule checkpoints (contains, min_length) with the one evaluator you can't write as a predicate — an **LLM-as-judge** that grades the output against a criterion. The judge plugs into the same harness as the rule checks.

## 1. Learn the theory
Read **Chapter 13** of the book. Every code listing in §13.5 is injected from
[`solution/eval_suite.py`](solution/eval_suite.py).

## 2. What you build
The eval harness, `target`, and the judge system prompt are **given**. In
[`starter/eval_suite.py`](starter/eval_suite.py) you implement:
- **`llm_judge(client, criterion, threshold)`** — a `Checkpoint` that asks a model to score the
  output and passes iff score ≥ threshold (malformed verdict → fail safely).
- **`build_cases(judge_client)`** — cases mixing rule checks with the judge.
- **`evaluate(target_fn, judge_client)`** — default a deterministic judge, then `run_suite`.

Difficulty: **medium/hard**. Deterministic and offline via a scripted judge.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch13-evaluating-agent-performance
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch13-evaluating-agent-performance
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch13-evaluating-agent-performance
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Complete the three **TODO**s in `starter/eval_suite.py`, then run the tests:
```bash
pytest tests        # red until llm_judge, build_cases, and evaluate are done
```
The suite checks the judge passes/fails on its threshold and fails safely on an unparseable verdict, a
lenient judge yields a perfect score, a harsh judge lowers it even when rule checks pass, a failing
target is caught, and the cases include a judge checkpoint.

Run it directly:
```bash
python solution/eval_suite.py
```

## 5. If you get stuck
The complete version is [`solution/eval_suite.py`](solution/eval_suite.py):
```bash
ORK_TARGET=solution pytest tests
```

## 6. Going further
See the book's Exercises 13.7–13.8: build a **judge panel** with majority vote to damp noise
(medium/hard); add direct and indirect **prompt-injection** robustness cases (hard).
