<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 14 — Production Deployment

> **Build step 14 of 15.** Run agent work as an **async job** (queued → running → done/failed), then make it **resilient** with a **circuit breaker** that fast-fails while a dependency is unhealthy — the production pattern that stops a failing dependency from taking the whole service down.

## 1. Learn the theory
Read **Chapter 14** of the book. Every code listing in §14.5 is injected from
[`solution/job_runner.py`](solution/job_runner.py).

## 2. What you build
`JobQueue`/`Job`/`JobStatus` and `CircuitBreaker`/`CircuitOpenError` are **given**. In
[`starter/job_runner.py`](starter/job_runner.py) you implement:
- **`run_job(work)`** — run an async job to completion on a `JobQueue`, return the finished `Job`.
- **`run_resilient(work, breaker)`** — fast-fail while the breaker is open; else run and report the
  outcome to the breaker.

Difficulty: **medium/hard**. Deterministic and offline (async tests via `pytest-asyncio`).

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch14-production-deployment
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch14-production-deployment
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch14-production-deployment
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Complete the two **TODO**s in `starter/job_runner.py`, then run the tests:
```bash
pytest tests        # red until run_job and run_resilient are done
```
The suite checks a job runs to a result, a failing job is captured (not raised), a success keeps the
breaker closed, consecutive failures **open** it, an open breaker **fast-fails without running the
work**, and it **half-opens** after the cooldown.

Run it directly:
```bash
python solution/job_runner.py
```

## 5. If you get stuck
The complete version is [`solution/job_runner.py`](solution/job_runner.py):
```bash
ORK_TARGET=solution pytest tests
```

## 6. Going further
See the book's Exercises 14.8–14.9: add **bounded retry with backoff** inside `run_resilient`
(medium/hard); build a **`FailoverRunner`** over primary+secondary breakers (hard).
