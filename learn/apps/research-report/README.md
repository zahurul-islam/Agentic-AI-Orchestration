# `apps/research-report` — FastAPI research-to-report service and dashboard

> **Chapter(s):** Chapters 4–15. Part of OrchestraKit — see the repo-root README for the full chapter map.

This is the reference product built on OrchestraKit. Chapter 4 stands up the backbone: a FastAPI service that wraps a `LeadAgent` and serves a zero-build React + Tailwind dashboard from `server/static/index.html`. Each subsequent chapter grafts new capabilities onto the same running service — multi-agent coordination (Ch. 6), graph-based research engines (Ch. 8+), agent protocols MCP and A2A (Ch. 11), RAG memory (Ch. 12), evals (Ch. 13), async jobs and tracing (Ch. 14), and governance / kill-switch controls (Ch. 15).

The service is intentionally injectable: `create_app(lead, coordinator)` accepts pre-built objects so tests can swap in deterministic offline fakes (a `ScriptedProvider`-backed `LeadAgent`) without touching real LLMs or the network.

## Files

| File | Role |
|---|---|
| `server/__init__.py` | Package marker; module-level docstring names this as the Chapter 4 backbone. |
| `server/app.py` | The entire FastAPI application. Defines `build_default_lead()`, `create_app()`, all request/response models, every `/api/*` route, the `/mcp` and `/a2a` protocol endpoints, governance endpoints, and the module-level `app` instance used by `uvicorn`. Also defines the demo `_shell` tool and the `protocol_guard` dependency. |

## Key API

### Factory functions

```python
def build_default_lead() -> LeadAgent
```
Builds the production `LeadAgent`: uses `OpenAIProvider` when `OPENAI_API_KEY` is set, otherwise falls back to the offline `EchoProvider`. Registers `default_skills()`, `default_tools()`, and the demo `_shell` tool.

```python
def create_app(
    lead: LeadAgent | None = None,
    coordinator: Coordinator | None = None,
) -> FastAPI
```
Assembles and returns the full FastAPI application. Both arguments are optional; omitting them calls `build_default_lead()` and `build_research_coordinator()`. Wraps `lead.tools` with a `GovernedToolRegistry` (Chapter 15 demo governor). The returned app is also bound to the module-level name `app` for `uvicorn`.

### Request models

```python
class RunRequest(BaseModel):
    task: str          # 1–8000 chars
    engine: str | None # "native_graph" | "langgraph" | None

class IndexRequest(BaseModel):
    documents: list[dict]   # [{id, text, source?}]

class AskRequest(BaseModel):
    question: str      # 1–4000 chars
    k: int             # 1–10, default 3

class KillRequest(BaseModel):
    engaged: bool = True

class ApprovalDecision(BaseModel):
    decision: str      # "approve" | "deny"
```

### Demo tool

```python
@tool(name="shell", description="Run a shell command (SENSITIVE — requires human approval).")
def _shell(cmd: str) -> str
```
A simulated-only tool that exists to demonstrate a policy-gated capability in the governance layer; it never executes real shell commands.

## Usage

### Start the backend

```bash
# from repo root, with venv active and `pip install -e ".[dev]"` done
cd apps/research-report
uvicorn server.app:app --reload --port 8000
```

By default the offline `EchoProvider` is used. Set `OPENAI_API_KEY` (and optionally `ORK_MODEL`, default `gpt-4o-mini`) to route through a real model.

### Core API endpoints

| Method | Path | What it does |
|---|---|---|
| `GET` | `/api/health` | Service status, active provider name, and model. |
| `GET` | `/api/skills` | List of skills registered on the `LeadAgent`. |
| `POST` | `/api/run` | Run a task through the `LeadAgent`; returns `answer`, `skill_used`, `routed_to`, `tokens`, `total_cost`. |
| `POST` | `/api/research` | Multi-agent research path: planner → parallel subagents → synthesizer. Pass `engine` to swap the graph/framework engine (Ch. 8+). |
| `POST` | `/api/jobs` | Submit a research run as a tracked async job; returns `job_id` and `status`. |
| `GET` | `/api/jobs/{job_id}` | Poll a submitted job. |
| `GET` | `/api/traces` | Return all Tracer spans recorded during the session. |
| `GET` | `/api/evals` | Run the default eval suite (Ch. 13); returns `pass_rate`, `grounding_failure_rate`, `avg_latency_s`, `total_tokens`, and per-case results. |
| `POST` | `/api/memory/index` | Index a list of `{id, text, source?}` documents into the in-process `RAGRetriever`. |
| `POST` | `/api/ask` | Retrieve top-`k` chunks from memory and return a grounded answer with source attributions. |

### Protocol endpoints

| Method | Path | What it does |
|---|---|---|
| `POST` | `/mcp` | JSON-RPC 2.0 Model Context Protocol endpoint; exposes the `LeadAgent`'s tools to external MCP clients. |
| `GET` | `/.well-known/agent-card.json` | A2A Agent Card (v0.3.0 path) advertising the agent's name, description, URL, and skills (`research`, `answer`). Also served at the legacy `/.well-known/agent.json` for backward compatibility. |
| `POST` | `/a2a` | Current A2A JSON-RPC endpoint (`message/send`, `message/stream`, `tasks/get`, `tasks/cancel`). |
| `POST` | `/a2a/tasks/send` | Legacy A2A shim; delegates to the deprecated `send_task` handler. Prefer `POST /a2a`. |

Both `/mcp` and `/a2a*` are protected by the `protocol_guard` dependency: optional Bearer / `X-API-Key` auth (enabled by setting `ORCHESTRAKIT_API_KEY`) and a sliding-window rate limiter (`ORCHESTRAKIT_RATE_LIMIT` calls per 60 s, default 120).

### Governance endpoints (Chapter 15)

| Method | Path | What it does |
|---|---|---|
| `POST` | `/api/governance/kill` | Engage or disengage the kill switch (`{"engaged": true/false}`). |
| `GET` | `/api/governance/audit` | Return the full audit log of tool invocations. |
| `GET` | `/api/governance/approvals` | List pending human-approval requests for sensitive tools. |
| `POST` | `/api/governance/approvals/{request_id}` | Approve or deny a pending request (`{"decision": "approve" \| "deny"}`). |

### Dashboard

The zero-build dashboard is served at `GET /` from `server/static/index.html` (React 18 UMD + Tailwind CDN + Babel standalone — no Node toolchain needed). It shows the provider/model banner, the skills sidebar, a task input that calls `POST /api/run`, and an eval-metrics panel that calls `GET /api/evals` on load.

The production dashboard is a Vite + React + TypeScript + Tailwind app in `web/`:

```bash
cd apps/research-report/web
npm install
npm run dev          # http://localhost:5173, proxies /api to the backend on :8000
npm run build        # type-checks and emits a production bundle
```

Both dashboards implement the same design contract described in `diagrams/figma/ch04-dashboard-v1.md`.

### Environment variables

| Variable | Default | Effect |
|---|---|---|
| `OPENAI_API_KEY` | _(unset)_ | When set, switches from `EchoProvider` to `OpenAIProvider`. |
| `ORK_MODEL` | `gpt-4o-mini` | Model name passed to the OpenAI provider. |
| `ORCHESTRAKIT_API_KEY` | _(unset)_ | When set, requires callers to present this key on protocol endpoints. |
| `ORCHESTRAKIT_RATE_LIMIT` | `120` | Maximum protocol-endpoint calls per 60-second window per client. |

## Tests

`tests/test_app.py` is the primary test file for this package. It uses `fastapi.testclient.TestClient` with a `ScriptedProvider`-backed `LeadAgent` injected via `create_app(lead)`, making all tests deterministic and offline. It verifies:

- `GET /api/health` returns `status: ok` and the correct provider name.
- `GET /api/skills` lists the default skills (`outline`, `summarize`, `answer`, `calculate`).
- `POST /api/run` routes correctly to the `calculate` skill and returns `answer: "171"`.
- `POST /api/run` with an empty task returns HTTP 422 (Pydantic `min_length` validation).
- `POST /api/research` with an injected deterministic `Coordinator` returns two assignments and an answer prefixed with `REPORT:`.
- `POST /api/research` with `engine: "native_graph"` returns four research-angle results from the graph engine.
