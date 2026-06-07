<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# Chapter 8 — LangGraph Deep Dive

> **Build step 8 of 15.** The best way to learn LangGraph is to build the use case it was made
> for: a **multi-agent system with a supervisor agent**. A supervisor receives a user query and
> routes it to specialist workers — a **web research** agent, a **RAG** agent, and an **NL2SQL**
> agent — looping until it can answer, then composing a final response.

```
                         User query
                             │
                             ▼
                    ┌──────────────────┐
              ┌────▶│   Supervisor     │── FINISH ──▶ compose ──▶ final answer
              │     │  (orchestrates)  │
              │     └────────┬─────────┘
              │   routes to one specialist, then they report back
              │     ┌────────┼─────────┐
              │     ▼        ▼         ▼
        ┌───────────┐ ┌──────────┐ ┌──────────┐
        │Web Research│ │   RAG    │ │  NL2SQL  │
        │   Agent    │ │  Agent   │ │  Agent   │
        └─────┬──────┘ └────┬─────┘ └────┬─────┘
              └─────────────┴────────────┘  (each appends to `findings`, returns to supervisor)
```

OrchestraKit (`orchestrakit.multiagent`) supplies the three worker agents and the supervisor
router; **you write the LangGraph wiring** — the `StateGraph`, the reduced `findings` channel,
the conditional edges that make the supervisor loop, and the finish path.

## 1. Learn the theory
Read **Chapter 8** of the book first:
[`../../docs/chapters/ch08-langgraph-deep-dive.md`](../../docs/chapters/ch08-langgraph-deep-dive.md).
Every code listing in that chapter is the exact contents of
[`solution/supervisor_graph.py`](solution/supervisor_graph.py).

## 2. What you build
In [`starter/supervisor_graph.py`](starter/supervisor_graph.py):

- **`AgentState`** — the shared state; `findings` is a **reduced** channel
  (`Annotated[list, operator.add]`) so each worker's result is appended as the supervisor loops.
- **`route_from_supervisor(state)`** — the conditional-edge router (reads `state["next"]`).
- **`build_supervisor_graph(...)`** — adds the supervisor + three worker nodes + `compose`, the
  conditional edge `supervisor → {web_research | rag | nl2sql | FINISH→compose}`, the worker→supervisor
  back-edges, and `compose → END`.
- **`run_supervisor(query, ...)`** — wires OrchestraKit's agents into the graph and runs a query.
- **`run_supervisor_checkpointed` / `load_checkpoint`** — the deep-dive feature: compile with a
  `MemorySaver` checkpointer so state is **durably persisted per `thread_id`**, then read it back.
  (Checkpointing resumes from the last snapshot; a node-level `RetryPolicy` retries a flaky node —
  the two are orthogonal. `web_research` carries a `RetryPolicy` in the solution.)
- **`stream_supervisor`** — observe the run live: `app.stream(..., stream_mode="updates")` yields one
  event per node so each routing decision and finding can be logged/traced (the hook for tracing +
  per-turn cost accounting).

Difficulty: **medium/hard**. Real LangGraph runtime; deterministic and offline.

## 3. Set up the environment
LangGraph supports Python 3.10–3.13.

**One command** creates an isolated `.venv` and installs this chapter's dependencies.

Linux / macOS:
```bash
cd learn/ch08-langgraph-deep-dive
./setup.sh
```
Windows (PowerShell):
```powershell
cd learn/ch08-langgraph-deep-dive
.\setup.ps1
```
<details>
<summary>Prefer to set it up by hand?</summary>

```bash
cd learn/ch08-langgraph-deep-dive
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```
</details>

## 4. Do the task
Work through **TODO 1 → 6** in `starter/supervisor_graph.py`, running the tests until green:

```bash
pytest tests        # tests YOUR starter — red until the TODOs are done
```

The tests are deterministic and offline: a `ScriptedProvider` drives the supervisor's routing,
the workers use OrchestraKit's offline providers + a stub search + an in-memory SQLite DB — no API
key, no network — yet the graph is the genuine LangGraph runtime. They check the supervisor routes
through all three workers and finishes; can finish early; `findings` carries the `operator.add`
reducer; NL2SQL runs real SQL; the graph has the supervisor + three workers; and the
**checkpointer durably persists state per thread** (with thread isolation).

Run your system directly:

```bash
python solution/supervisor_graph.py "which region has the highest revenue, and how do agents work?"
```

## 5. If you get stuck
The complete, working version is
[`solution/supervisor_graph.py`](solution/supervisor_graph.py):

```bash
ORK_TARGET=solution pytest tests
```

## 6. Going further
See the book's Exercises 8.4–8.6: add a `calculator` worker (medium); confirm `GraphRecursionError`
at a lowered budget (medium); turn the checkpointer into a real **resume across turns** plus a
`human_review` **interrupt** before `compose` (hard).

## Exercises
See the **Exercises** at the end of Chapter 8 in the book; complete solutions are in
[`../../docs/appendix-solutions.md`](../../docs/appendix-solutions.md).
