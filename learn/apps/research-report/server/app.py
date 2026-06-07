# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""FastAPI backend for the Research-to-Report dashboard.

Endpoints (all under /api):
    GET  /api/health   -> service + provider status
    GET  /api/skills   -> the LeadAgent's available skills
    POST /api/run      -> run a task through the LeadAgent; returns answer + which skill + usage

The app is built by `create_app(lead=...)`. Injecting the LeadAgent keeps the service testable:
tests pass a LeadAgent backed by a ScriptedProvider (deterministic, offline), while the real
deployment uses `build_default_lead()` (EchoProvider offline, or OpenAI when OPENAI_API_KEY is set).

The dashboard (a React + Tailwind page) is served at "/" from server/static/index.html.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from orchestrakit.governance.limits import RateLimiter

from orchestrakit.agents.lead import LeadAgent
from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.memory.rag import Document, RAGRetriever, grounded_answer
from orchestrakit.obs.tracing import Tracer
from orchestrakit.protocols.a2a import A2AServer, AgentCard, AgentSkill
from orchestrakit.protocols.mcp import MCPServer
from orchestrakit.runtime.coordinator import Coordinator
from orchestrakit.runtime.jobs import JobQueue
from orchestrakit.runtime.research import build_research_coordinator
from orchestrakit.skills import SkillRegistry, default_skills
from orchestrakit.governance.egress import is_allowed_url
from orchestrakit.governance.governor import (
    GovernedToolRegistry,
    build_default_governor,
    build_demo_governor,
)
from orchestrakit.tools import ToolRegistry, default_tools
from orchestrakit.tools.base import tool

_STATIC_DIR = Path(__file__).parent / "static"


@tool(name="shell", description="Run a shell command (SENSITIVE — requires human approval).")
def _shell(cmd: str) -> str:
    # Simulated: we never actually run a shell. It exists to demonstrate a policy-gated tool.
    return f"(simulated) would run: {cmd}"


@tool(name="fetch_url", description="Fetch a URL (restricted to an allow-list of domains).")
def _fetch_url(url: str) -> str:
    # Egress control (Chapter 15 §15.8): a domain allow-list denies exfiltration to off-list hosts
    # (e.g. evil.example) at the boundary, even though `fetch_url` itself is an allowed read tool.
    # Simulated fetch — we never hit the network; we only demonstrate the allow-list gate.
    if not is_allowed_url(url):
        return f"Error: domain not on allow-list, refusing to fetch: {url}"
    return f"(simulated) fetched: {url}"


class KillRequest(BaseModel):
    engaged: bool = True


class ApprovalDecision(BaseModel):
    decision: str = Field(..., pattern="^(approve|deny)$")


class RunRequest(BaseModel):
    task: str = Field(..., min_length=1, max_length=8000)
    engine: str | None = Field(default=None, description="optional research engine: native_graph | langgraph")


class IndexRequest(BaseModel):
    documents: list[dict] = Field(..., description="[{id, text, source?}] documents to index")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    k: int = Field(default=3, ge=1, le=10)


def build_default_lead() -> LeadAgent:
    """The production wiring: OpenAI if a key is present, otherwise the offline EchoProvider."""
    if os.environ.get("OPENAI_API_KEY"):
        from orchestrakit.core.providers.openai import OpenAIProvider

        client = LLMClient(OpenAIProvider(), model=os.environ.get("ORK_MODEL", "gpt-4o-mini"),
                           default_options={"temperature": 0})
    else:
        client = LLMClient(EchoProvider(prefix="echo:"), model="echo")
    skills = SkillRegistry(default_skills())
    # Include the sensitive demo tool (_shell) and the egress-gated read tool (_fetch_url).
    tools = ToolRegistry([*default_tools(), _shell, _fetch_url])
    return LeadAgent("lead", client, skills, tools=tools)


def create_app(lead: LeadAgent | None = None, coordinator: Coordinator | None = None) -> FastAPI:
    lead = lead or build_default_lead()
    coordinator = coordinator or build_research_coordinator()
    app = FastAPI(title="Research-to-Report", version="1.0.0")

    # --- Governance (Chapter 15): wrap the capability boundary with a control plane -------
    # The shipped default is the PRODUCTION posture: build_default_governor() — default-deny +
    # an explicit allow-list of safe builtins, so nothing runs unless it is explicitly permitted
    # (closing the fail-safe-defaults loop the book has promised since Chapter 3). The allow-by-
    # default *teaching* governor is opt-in only, via ORK_DEMO_GOVERNOR=1, so the deployable app
    # never ships the posture the chapter calls unsafe. Sensitive tools require human approval in
    # both; the GovernedToolRegistry also applies egress filtering (secret redaction + off-list
    # URL stripping) to every tool result.
    if os.environ.get("ORK_DEMO_GOVERNOR") == "1":
        governor = build_demo_governor()  # DEMO ONLY: allow-by-default; unknown tools run
    else:
        governor = build_default_governor()  # shipped default: default-deny / allow-list
    lead.tools = GovernedToolRegistry(lead.tools or ToolRegistry(default_tools()), governor)

    @app.post("/api/governance/kill")
    def kill(req: KillRequest) -> dict:
        governor.engage_kill_switch(req.engaged)
        return {"kill_switch": governor.kill_switch}

    @app.get("/api/governance/audit")
    def audit() -> dict:
        return {"entries": governor.audit.to_list()}

    @app.get("/api/governance/approvals")
    def approvals() -> dict:
        return {"pending": [r.to_dict() for r in governor.gate.pending()]}

    @app.post("/api/governance/approvals/{request_id}")
    def resolve_approval(request_id: str, body: ApprovalDecision) -> dict:
        ok = (governor.gate.approve(request_id) if body.decision == "approve"
              else governor.gate.deny(request_id))
        return {"resolved": ok, "decision": body.decision}

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "provider": lead.client.provider.name, "model": lead.client.model}

    @app.get("/api/skills")
    def skills() -> list[dict]:
        return [{"name": s.name, "description": s.description} for s in lead.skills]

    @app.post("/api/run")
    def run(req: RunRequest) -> dict:
        before = lead.client.total_usage.total_tokens
        result = lead.run(req.task)
        used = lead.client.total_usage.total_tokens - before
        return {
            "answer": result.answer,
            "skill_used": result.skill_used,
            "routed_to": result.routed_to,
            "tokens": used,
            "total_cost": round(lead.client.total_cost, 6),
        }

    @app.post("/api/research")
    async def research(req: RunRequest) -> dict:
        # If an engine is named, run the swappable graph/framework engine (Chapter 8+).
        if req.engine:
            from orchestrakit.engines import get_engine

            outcome = get_engine(req.engine).run(req.task)
            return {
                "answer": outcome.report,
                "engine": outcome.engine,
                "assignments": [{"role": role, "task": ""} for role, _ in outcome.sections],
                "results": [{"role": role, "output": out} for role, out in outcome.sections],
                "revisions": outcome.revisions,
                "tokens": outcome.tokens,
            }
        # Default multi-agent path: plan -> parallel researchers -> synthesize (Chapter 6). Async
        # so the parallel workers run concurrently without blocking the server's event loop.
        result = await coordinator.run(req.task)
        return {
            "answer": result.answer,
            "engine": "coordinator",
            "assignments": [{"role": a.role, "task": a.task} for a in result.assignments],
            "results": [{"role": r.role, "output": r.output} for r in result.results],
            "tokens": result.total_usage.total_tokens,
        }

    # --- Production: jobs + tracing (Chapter 14) ------------------------------------------
    jobs = JobQueue()
    # Recent finished traces, keyed by trace_id. A *per-request* Tracer (below) prevents
    # concurrent requests from interleaving spans or corrupting the parent/child stack — a single
    # shared tracer would mix every request's spans into one flat, unreconstructable list.
    recent_traces: dict[str, list[dict]] = {}

    @app.post("/api/jobs")
    async def submit_job(req: RunRequest) -> dict:
        # Submit a research run as a job. Traced so we can see its span timing in /api/traces.
        request_tracer = Tracer()  # one tracer (and one trace_id) per request

        async def factory():
            with request_tracer.span("job.research", task=req.task):
                result = await coordinator.run(req.task)
                return {"answer": result.answer,
                        "assignments": [a.role for a in result.assignments]}

        job = await jobs.run(factory)  # offline jobs are fast; one event loop, deterministic
        recent_traces[request_tracer.trace_id] = request_tracer.to_list()
        return {"job_id": job.id, "status": job.status.value,
                "trace_id": request_tracer.trace_id}

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict:
        job = jobs.get(job_id)
        if job is None:
            return {"error": "not found"}
        return job.to_dict()

    @app.get("/api/traces")
    def traces() -> dict:
        # Grouped by trace_id: spans sharing a trace_id form one request's tree.
        return {"traces": recent_traces,
                "spans": [s for spans in recent_traces.values() for s in spans]}

    # --- Evals (Chapter 13) ---------------------------------------------------------------
    @app.get("/api/evals")
    def evals(engine: str = "native_graph") -> dict:
        from orchestrakit.evals.research_suite import run_default

        return run_default(engine).to_dict()

    # --- Memory & RAG (Chapter 12) --------------------------------------------------------
    retriever = RAGRetriever()  # per-app long-term memory (in-process vector store)

    @app.post("/api/memory/index")
    def memory_index(req: IndexRequest) -> dict:
        docs = [Document(id=d.get("id", f"doc-{i}"), text=d.get("text", ""),
                         source=d.get("source", "")) for i, d in enumerate(req.documents)]
        added = retriever.index(docs)
        return {"chunks_indexed": added, "total_chunks": len(retriever.store)}

    @app.post("/api/ask")
    def ask(req: AskRequest) -> dict:
        chunks = retriever.retrieve(req.question, k=req.k)
        answer = grounded_answer(lead.client, req.question, chunks)
        return {
            "answer": answer,
            "sources": [{"source": c.source, "score": round(c.score, 4)} for c in chunks],
        }

    # --- Agent protocols (Chapter 11) -----------------------------------------------------
    # Protocol endpoints (/mcp, /a2a, /a2a/tasks/send) are guarded by an OPTIONAL auth +
    # rate-limit dependency. Auth is OFF by default (so the offline demo just works); set the env
    # var ORCHESTRAKIT_API_KEY to require callers to present it as a Bearer token (Authorization:
    # Bearer <key>) or an X-API-Key header. Rate limiting is always on: at most
    # ORCHESTRAKIT_RATE_LIMIT calls per 60s window per client (keyed by API key or client IP).
    api_key = os.environ.get("ORCHESTRAKIT_API_KEY")
    rate_limit = int(os.environ.get("ORCHESTRAKIT_RATE_LIMIT", "120"))
    protocol_limiter = RateLimiter(limit=rate_limit, window=60.0)

    def protocol_guard(
        request: Request,
        authorization: str | None = Header(default=None),
        x_api_key: str | None = Header(default=None),
    ) -> None:
        """Optional bearer/API-key auth + rate limiting for the protocol endpoints."""
        client_key = "anonymous"
        if api_key:  # auth enabled only when the env var is set
            presented = x_api_key
            if not presented and authorization and authorization.startswith("Bearer "):
                presented = authorization[len("Bearer "):].strip()
            if presented != api_key:
                raise HTTPException(status_code=401, detail="invalid or missing API key")
            client_key = presented
        else:
            client_key = request.client.host if request.client else "anonymous"
        if not protocol_limiter.allow(f"protocol:{client_key}"):
            raise HTTPException(status_code=429, detail="rate limit exceeded")

    # MCP: expose the LeadAgent's tools over the Model Context Protocol (JSON-RPC at /mcp).
    mcp_server = MCPServer(lead.tools or ToolRegistry(default_tools()), version="0.11.0")

    @app.post("/mcp")
    def mcp_endpoint(request: dict, _: None = Depends(protocol_guard)) -> dict:
        return mcp_server.handle(request) or {"jsonrpc": "2.0", "id": None, "result": {}}

    # A2A: advertise an Agent Card and accept delegated tasks (run them through the LeadAgent).
    # The card's `url` points at the JSON-RPC endpoint (/a2a), per the current A2A spec.
    a2a_server = A2AServer(
        AgentCard(
            name="research-report-agent",
            description="Runs research tasks and answers questions via OrchestraKit skills.",
            url="/a2a",
            skills=[AgentSkill("research", "Research", "Plan + research a topic into a report"),
                    AgentSkill("answer", "Answer", "Answer a question using available skills")],
        ),
        handler=lambda text: lead.run(text).answer,
    )

    # A2A v0.3.0 renamed the discovery path to /.well-known/agent-card.json; we serve that as
    # the canonical location and keep /.well-known/agent.json as a v0.2.x backward-compat alias.
    @app.get("/.well-known/agent-card.json")
    @app.get("/.well-known/agent.json")
    def agent_card() -> dict:
        return a2a_server.agent_card()

    @app.post("/a2a")
    def a2a_jsonrpc(request: dict, _: None = Depends(protocol_guard)) -> dict:
        """Current A2A endpoint: JSON-RPC 2.0 (message/send, message/stream, tasks/get, tasks/cancel)."""
        return a2a_server.handle(request)

    @app.post("/a2a/tasks/send")
    def a2a_send(payload: dict, _: None = Depends(protocol_guard)) -> dict:
        """LEGACY A2A endpoint — delegates to the deprecated send_task shim. Prefer POST /a2a."""
        return a2a_server.send_task(payload)

    # Dashboard (served only if the static page exists, so tests don't require it).
    if _STATIC_DIR.exists():
        @app.get("/")
        def index() -> FileResponse:
            return FileResponse(_STATIC_DIR / "index.html")

        app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")

    return app


# Module-level app for `uvicorn server.app:app`.
app = create_app()
