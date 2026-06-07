# OrchestraKit Reference

OrchestraKit is a from-scratch, dependency-light **multi-agent orchestration framework**. It is one
installable package — [`learn/orchestrakit/`](../orchestrakit/) — grown across 15 chapters, with every
symbol importable from the top level:

```python
from orchestrakit import Agent, Message, Role, LLMClient, ToolRegistry, Subagent, Coordinator, Governor
```

The top-level [`orchestrakit/__init__.py`](../orchestrakit/__init__.py) re-exports the full public API
(≈150 symbols). This document walks the package subpackage by subpackage, in the order the book builds
it. Each section links to the source.

- [Design principles](#design-principles)
- [Package map](#package-map)
- [core — messages, agents, the LLM client](#core)
- [tools — typed, governed tool calls](#tools)
- [patterns — ReAct and Reflection](#patterns)
- [skills & agents — the single-agent router](#skills--agents)
- [runtime — subagents, teams, swarms, jobs, recovery](#runtime)
- [graph — a from-scratch StateGraph](#graph)
- [engines — one interface, many runtimes](#engines)
- [crew & conversation — from-scratch CrewAI and AutoGen](#crew--conversation)
- [multiagent — the LangGraph supervisor app](#multiagent)
- [protocols — MCP and A2A](#protocols)
- [memory — embeddings, vector store, RAG](#memory)
- [evals — checkpoint-based evaluation](#evals)
- [obs — tracing and structured logging](#obs)
- [governance — the control plane](#governance)
- [cli — runnable demos](#cli)

---

## Design principles

1. **One package, grown incrementally.** No per-chapter copies; later chapters extend earlier modules.
   File banners (`# OrchestraKit · Chapter N`) record where each piece is introduced.
2. **Offline and deterministic by default.** A scripted/echo provider makes every test and demo run
   with no API key and no network, so behavior is reproducible.
3. **Immutable data at the seams.** [`Message`](../orchestrakit/core/message.py) and most result
   types are frozen dataclasses; orchestration never mutates shared state — the property that makes
   the parallelism in [`runtime/`](../orchestrakit/runtime/) safe.
4. **A single capability boundary.** Every side-effecting action flows through one
   [`ToolRegistry`](../orchestrakit/tools/registry.py) seam, which is exactly where the
   [`Governor`](../orchestrakit/governance/governor.py) enforces policy.
5. **Teach-then-adapt.** A from-scratch implementation of each framework is the lesson; a thin adapter
   onto the real library is the production path, chosen via [`engines/`](../orchestrakit/engines/).

## Package map

| Subpackage | Purpose | Introduced |
|------------|---------|-----------|
| [`core/`](../orchestrakit/core/) | `Message`, `Agent` ABC, the LLM client + providers | Ch 1–2 |
| [`tools/`](../orchestrakit/tools/) | typed, idempotent, timed tool calls | Ch 3 |
| [`patterns/`](../orchestrakit/patterns/) | ReAct and Reflection loops | Ch 3 |
| [`skills/`](../orchestrakit/skills/) · [`agents/`](../orchestrakit/agents/) | skill registry + the `LeadAgent` router | Ch 4 |
| [`runtime/`](../orchestrakit/runtime/) | subagents, coordinator, swarm, jobs, recovery | Ch 5–7, 14 |
| [`graph/`](../orchestrakit/graph/) | a from-scratch `StateGraph` | Ch 8 |
| [`engines/`](../orchestrakit/engines/) | one research-engine interface over many runtimes | Ch 8–10 |
| [`crew/`](../orchestrakit/crew/) | a from-scratch role crew | Ch 9 |
| [`conversation/`](../orchestrakit/conversation/) | a from-scratch group chat | Ch 10 |
| [`multiagent.py`](../orchestrakit/multiagent.py) | the LangGraph supervisor application | Ch 8 |
| [`protocols/`](../orchestrakit/protocols/) | MCP and A2A servers | Ch 11 |
| [`memory/`](../orchestrakit/memory/) | embeddings, vector store, RAG, short-term memory | Ch 12 |
| [`evals/`](../orchestrakit/evals/) | checkpoint-based eval harness | Ch 13 |
| [`obs/`](../orchestrakit/obs/) | tracing, structured logging, OTel bridge | Ch 14 |
| [`governance/`](../orchestrakit/governance/) | policy, approval, audit, rate limit, kill switch | Ch 15 |
| [`cli/`](../orchestrakit/cli/) | one runnable demo per chapter | all |

---

## core

[`orchestrakit/core/`](../orchestrakit/core/) — the substrate every other module builds on.

- [`message.py`](../orchestrakit/core/message.py) — `Message` (a frozen, role-typed message) and the
  `Role` enum. The history `h_t` an agent reasons over is a list of these.
- [`agent.py`](../orchestrakit/core/agent.py) — the `Agent` abstract base class: the perceive–reason–act
  loop contract every agent implements.
- [`echo.py`](../orchestrakit/core/echo.py) — `EchoAgent`, the minimal one-method agent.
- [`llm.py`](../orchestrakit/core/llm.py) — `LLMClient` (retries, backoff, cumulative `Usage`
  accounting, streaming), the `LLMProvider` protocol, `LLMResponse`, `StreamChunk`, and the error
  hierarchy `LLMError` / `LLMTransientError`.
- [`providers/`](../orchestrakit/core/providers/) — provider implementations behind one interface:
  [`echo.py`](../orchestrakit/core/providers/echo.py) (offline default),
  [`scripted.py`](../orchestrakit/core/providers/scripted.py) (deterministic canned replies for tests),
  [`gemma.py`](../orchestrakit/core/providers/gemma.py) (`build_gemma_client()` → local **Gemma 4** via
  Ollama), and [`openai.py`](../orchestrakit/core/providers/openai.py) (any OpenAI-compatible endpoint).
- [`llm_agent.py`](../orchestrakit/core/llm_agent.py) — `LLMAgent`, the agent whose `reason` step is a
  real model call.
- [`tokens.py`](../orchestrakit/core/tokens.py) — `estimate_cost` and a dependency-free token estimator
  for pre-flight budgeting.

```python
from orchestrakit import LLMClient, build_gemma_client
client = build_gemma_client()          # local Gemma 4; falls back to offline echo if no server
resp = client.complete([Message(Role.USER, "hello")])
print(resp.text, resp.usage.total_tokens)
```

## tools

[`orchestrakit/tools/`](../orchestrakit/tools/) — the **capability boundary**: the one place model
output becomes a side effect.

- [`base.py`](../orchestrakit/tools/base.py) — `Tool`, `ToolResult`, the `@tool` decorator, and the
  typed error hierarchy `ToolError` / `ToolInputError` / `ToolExecutionError` / `ToolTimeoutError`.
- [`registry.py`](../orchestrakit/tools/registry.py) — `ToolRegistry` (register, validate input against
  a JSON Schema, enforce timeouts, cache idempotent calls via `IdempotencyStore`).
- [`builtins.py`](../orchestrakit/tools/builtins.py) — `calculator`, `word_count`, `reverse`, and
  `default_tools()`.

## patterns

[`orchestrakit/patterns/`](../orchestrakit/patterns/) — the two foundational reasoning loops.

- [`react.py`](../orchestrakit/patterns/react.py) — `ReActAgent` interleaving reasoning and tool
  actions; `ReActResult` carries the inspectable `ReActStep` trace.
- [`reflection.py`](../orchestrakit/patterns/reflection.py) — `ReflectionAgent` (draft → critique →
  revise); `ReflectionResult` / `ReflectionRound`.

## skills & agents

The single-agent architecture of Chapter 4.

- [`skills/`](../orchestrakit/skills/) — `Skill` (protocol), `SkillRegistry`, the concrete
  [`ToolSkill`](../orchestrakit/skills/kinds.py) and [`LLMSkill`](../orchestrakit/skills/kinds.py),
  `SkillContext` / `SkillResult`, and `default_skills()`.
- [`agents/lead.py`](../orchestrakit/agents/lead.py) — `LeadAgent`, a router that selects and runs the
  right skill for a request; returns a `LeadResult`.

## runtime

[`orchestrakit/runtime/`](../orchestrakit/runtime/) — the orchestration primitives, from one delegated
worker up to a fault-tolerant team.

- [`subagent.py`](../orchestrakit/runtime/subagent.py) — `Subagent` (a worker run in a guaranteed-fresh
  context window) + `merge_result`, which folds only a compact `SubagentResult` back into the parent
  history. Context **isolation** is the load-bearing property (Ch 5).
- [`coordinator.py`](../orchestrakit/runtime/coordinator.py) — `Coordinator`: fan-out to parallel
  workers, then converge through an aggregator (`CoordinatorResult`, `WorkerResult`, `Assignment`).
- [`swarm.py`](../orchestrakit/runtime/swarm.py) — `Swarm` / `SwarmController` decentralized handoffs,
  plus the escalation framework `assess_tier` / `Tier` and `majority_vote` (Ch 7).
- [`jobs.py`](../orchestrakit/runtime/jobs.py) — `JobQueue`, `Job`, `JobStatus`
  (`queued → running → done/failed`): the submit→id→poll async contract (Ch 14).
- [`recovery.py`](../orchestrakit/runtime/recovery.py) — `CircuitBreaker` / `CircuitOpenError` and
  `resilient_gather` for contained partial failure (Ch 14).
- [`research.py`](../orchestrakit/runtime/research.py) — `build_research_coordinator` /
  `angle_planner`: the concrete Research-to-Report team that wires the above together.

```python
from orchestrakit import Subagent, merge_result
worker = Subagent(client=client, task="Summarize the attached doc in 3 bullets.")
result = worker.run(document_text)        # runs in an isolated window
parent_history = merge_result(parent_history, result)   # only the compact result returns
```

## graph

[`orchestrakit/graph/`](../orchestrakit/graph/) — a **from-scratch `StateGraph`** that mirrors
LangGraph's mental model so you understand what the real library does.
[`graph.py`](../orchestrakit/graph/graph.py) exports `StateGraph`, `CompiledGraph`, the `START` / `END`
sentinels, and `GraphError`: a typed shared state flows through nodes connected by static and
conditional edges, compiled into an executable graph.

## engines

[`orchestrakit/engines/`](../orchestrakit/engines/) — one `ResearchEngine` interface
([`base.py`](../orchestrakit/engines/base.py)) with multiple backing runtimes, selected at runtime by
`get_engine()` / `available_engines()` / `offline_engines()`. This is how the same Research-to-Report
task runs on the from-scratch engine *or* a real framework when its extra is installed:

- [`native_graph.py`](../orchestrakit/engines/native_graph.py) — the offline, from-scratch engine.
- [`langgraph_engine.py`](../orchestrakit/engines/langgraph_engine.py) — real **LangGraph** (Ch 8).
- [`crew_engine.py`](../orchestrakit/engines/crew_engine.py) (from-scratch) ·
  [`crewai_engine.py`](../orchestrakit/engines/crewai_engine.py) — real **CrewAI** (Ch 9).
- [`conversation_engine.py`](../orchestrakit/engines/conversation_engine.py) (from-scratch) ·
  [`autogen_engine.py`](../orchestrakit/engines/autogen_engine.py) — real **AutoGen/AG2** (Ch 10).
- [`flow.py`](../orchestrakit/engines/flow.py) — the shared research flow the engines drive.

## crew & conversation

The from-scratch counterparts to the framework deep dives:

- [`crew/crew.py`](../orchestrakit/crew/crew.py) — `Crew`, `CrewAgent`, `CrewTask`, `CrewOutput`: a
  role-playing crew with sequential and hierarchical processes (the lesson behind CrewAI, Ch 9).
- [`conversation/group_chat.py`](../orchestrakit/conversation/group_chat.py) — `GroupChat`,
  `ConversableAgent`, `round_robin`, `ConversationResult`: a dynamically-terminating group chat (the
  lesson behind AutoGen, Ch 10).

## multiagent

[`orchestrakit/multiagent.py`](../orchestrakit/multiagent.py) — the supervisor application built on
**real LangGraph**: a supervisor routes a query to specialist workers (web research, RAG, NL2SQL) and
loops until done. This is the worked example of Chapter 8.

## protocols

[`orchestrakit/protocols/`](../orchestrakit/protocols/) — interoperability (Ch 11).

- [`mcp.py`](../orchestrakit/protocols/mcp.py) — `MCPServer` over JSON-RPC (`initialize`, `tools/list`,
  `tools/call`); `MCP_PROTOCOL_VERSION` pins the implemented revision.
  [`mcp_stdio.py`](../orchestrakit/protocols/mcp_stdio.py) is the stdio transport.
- [`a2a.py`](../orchestrakit/protocols/a2a.py) — `A2AServer`, `AgentCard`, `AgentSkill`, and
  `A2A_PROTOCOL_VERSION`: task-oriented discovery and delegation between agents, with the Agent Card at
  a well-known URI.

## memory

[`orchestrakit/memory/`](../orchestrakit/memory/) — grounding agents in retrievable evidence (Ch 12).

- [`embeddings.py`](../orchestrakit/memory/embeddings.py) — the `Embedder` protocol, the offline
  `HashingEmbedder`, `OpenAIEmbedder`, and `cosine`.
- [`vector_store.py`](../orchestrakit/memory/vector_store.py) — `VectorStore`, `Document`, `StoredItem`,
  `SearchHit`: top-k nearest-neighbor retrieval.
- [`rag.py`](../orchestrakit/memory/rag.py) — `RAGRetriever`, `RetrievedChunk`, `chunk_text`, and
  `grounded_answer`: the retrieve-then-read pipeline with inline citations.
- [`short_term.py`](../orchestrakit/memory/short_term.py) — `ConversationMemory`: windowed working
  memory under a token budget.

## evals

[`orchestrakit/evals/`](../orchestrakit/evals/) — measuring agent behavior offline (Ch 13).

- [`checks.py`](../orchestrakit/evals/checks.py) — `Checkpoint` (a named, typed predicate) and the
  `COMPLETION` / `FORMAT` / `GROUNDING` kinds, plus check builders `contains`, `not_contains`,
  `grounded_in`, `no_forbidden`, `cites_sources`, `min_length`.
- [`harness.py`](../orchestrakit/evals/harness.py) — `run_suite`, `score_case`, and the report types
  `EvalCase` / `EvalOutput` / `EvalReport` / `CaseResult`.
- [`research_suite.py`](../orchestrakit/evals/research_suite.py) — a deliberately-imperfect suite that
  exercises the harness end to end.

## obs

[`orchestrakit/obs/`](../orchestrakit/obs/) — observability (Ch 14).

- [`tracing.py`](../orchestrakit/obs/tracing.py) — `Tracer`, `Span`, and the module-level `tracer`: a
  Dapper-style span tree, one tracer per request.
- [`logging.py`](../orchestrakit/obs/logging.py) — structured logging.
- [`otel.py`](../orchestrakit/obs/otel.py) — an optional OpenTelemetry bridge (`[otel]` extra) that
  replays the in-house spans into the OTel SDK.

## governance

[`orchestrakit/governance/`](../orchestrakit/governance/) — the control plane that makes the system
deployable (Ch 15). Everything funnels through one mediator placed at the tool seam.

- [`policy.py`](../orchestrakit/governance/policy.py) — `PolicyEngine`, `Rule`, `Effect`, `Action`,
  `Decision`: first-match rule evaluation with a default effect.
- [`governor.py`](../orchestrakit/governance/governor.py) — `Governor` and `GovernedToolRegistry`, plus
  `build_default_governor` (production **default-deny**) and `build_demo_governor` (allow-by-default
  teaching variant).
- [`approval.py`](../orchestrakit/governance/approval.py) — `ApprovalGate`, `ApprovalRequest`,
  `ApprovalStatus`: a human-in-the-loop gate with default-deny-while-pending.
- [`audit.py`](../orchestrakit/governance/audit.py) — `AuditLog` / `AuditEntry`: a tamper-evident
  SHA-256 hash chain with `verify()` (`GENESIS_HASH` anchors it).
- [`limits.py`](../orchestrakit/governance/limits.py) — `RateLimiter`.
- [`egress.py`](../orchestrakit/governance/egress.py) — outbound-network controls.
- Helpers: `allow_tools`, `deny_tools`, `require_approval_tools`, `deny_if_payload_contains`,
  `redact_secrets`, and the `SAFE_BUILTIN_TOOLS` / `SENSITIVE_TOOLS` sets.

```python
from orchestrakit import build_default_governor, GovernedToolRegistry, default_tools
gov = build_default_governor()                       # deny-by-default
registry = GovernedToolRegistry(default_tools(), governor=gov)
registry.call("calculator", expression="2+2")        # allowed, audited
```

## cli

[`orchestrakit/cli/`](../orchestrakit/cli/) — one runnable demo per chapter, exposed as console-scripts
(see [`pyproject.toml`](../pyproject.toml) `[project.scripts]`): `hello-agent`, `llm-demo`,
`react-demo`, `subagent-demo`, `coordinator-demo`, `swarm-demo`, `graph-demo`, `crew-demo`,
`autogen-demo`, `protocol-demo`, `rag-demo`, `eval-demo`, `ops-demo`, and `ship-demo` (the full stack).

---

See the **[Programming Guide](programming-guide.md)** for how these pieces are built up chapter by
chapter, and [`learn/README.md`](../README.md) for the course overview.
