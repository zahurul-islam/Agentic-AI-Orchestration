<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 7 — Swarm AI Architecture

> **Build step 7 of 15.** Build a **decentralized, robust handoff swarm** on real **LangGraph**:
> agents transfer control to each other by specialization with no central supervisor — and guard
> against the failure modes that make swarms fragile (**handoff cycles**, **dead ends**, runaway
> hops) by **escalating to a human**.

```
   query → triage ──handoff──▶ billing ──answer──▶ END
             └── cycle / no-fit / hop budget ──▶ escalate ──▶ END
```

OrchestraKit supplies the LLM client; **you write the agents and the LangGraph wiring** — the
self-routing agent (with cycle/escalation guards), the escalation node, the router, and the swarm's
defining feature: a conditional edge from *every* agent to *every* peer.

## 1. Learn the theory
Read **Chapter 7** of the book. Every listing in §7.5 is injected from
[`solution/support_swarm.py`](solution/support_swarm.py).

## 2. What you build
`SwarmState` (with the reduced `trace` channel) and `run_swarm` are **given**. In
[`starter/support_swarm.py`](starter/support_swarm.py) you implement:
- **`make_agent`** — answer, or hand off; escalate on a cycle, a dead end, or the hop budget.
- **`escalate_node`** — the terminal "hand to a human" node.
- **`route_swarm(state)`** — return the active next-hop (`peer` / `escalate` / `DONE`).
- **`build_support_swarm(client)`** — every agent → every peer, → escalate, → END.

Difficulty: **medium/hard**. Real LangGraph runtime; deterministic and offline.

## 3. Set up the environment
**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch07-swarm-ai-architecture
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch07-swarm-ai-architecture
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch07-swarm-ai-architecture
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Work **TODO 1 → 4** in `starter/support_swarm.py`, then:
```bash
pytest tests        # red until the TODOs are done
```
Tests run on the genuine LangGraph runtime (offline via a ScriptedProvider that fixes each agent's
handle/handoff decision). They check: a case is handed off then resolved; a multi-hop chain bounces
across the swarm; a **handoff cycle is detected and escalated**; a **dead-end handoff escalates**;
`trace` carries the `operator.add` reducer; and all specialists plus the escalation node are present.

Run it directly:
```bash
python solution/support_swarm.py "I was double charged on my invoice"
```

## 5. If you get stuck
The complete version is [`solution/support_swarm.py`](solution/support_swarm.py):
```bash
ORK_TARGET=solution pytest tests
```

## 6. Going further
See the book's Exercises 7.5–7.7: add a fourth specialist (medium); make escalation report **why**
it triggered — cycle / dead-end / budget (medium/hard); add **confidence-weighted** handoff (hard).
