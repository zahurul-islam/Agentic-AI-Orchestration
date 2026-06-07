# OrchestraKit · Chapters 1–15 — The OrchestraKit package
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""OrchestraKit — a from-scratch multi-agent orchestration framework.

Public surface grows chapter by chapter.
- Chapter 1: the Agent interface, the Message type, the reference EchoAgent.
- Chapter 2: the provider-agnostic LLM layer (LLMClient, providers, LLMAgent).
"""

from __future__ import annotations

from orchestrakit.agents import LeadAgent, LeadResult
from orchestrakit.conversation import ConversableAgent, ConversationResult, GroupChat
from orchestrakit.core.agent import Agent
from orchestrakit.core.echo import EchoAgent
from orchestrakit.core.llm import (
    LLMClient,
    LLMError,
    LLMProvider,
    LLMResponse,
    LLMTransientError,
    StreamChunk,
    Usage,
    estimate_cost,
)
from orchestrakit.core.llm_agent import LLMAgent
from orchestrakit.core.message import Message, Role
from orchestrakit.core.providers import (
    EchoProvider,
    GemmaProvider,
    ScriptedProvider,
    build_gemma_client,
)
from orchestrakit.crew import Crew, CrewAgent, CrewOutput, CrewTask
from orchestrakit.engines import (
    ConversationResearchEngine,
    CrewResearchEngine,
    NativeGraphResearchEngine,
    ResearchEngine,
    ResearchOutcome,
    available_engines,
    get_engine,
    offline_engines,
)
from orchestrakit.evals import (
    Checkpoint,
    EvalCase,
    EvalOutput,
    EvalReport,
    run_suite,
)
from orchestrakit.governance import (
    GENESIS_HASH,
    SAFE_BUILTIN_TOOLS,
    SENSITIVE_TOOLS,
    Action,
    ApprovalGate,
    ApprovalRequest,
    ApprovalStatus,
    AuditEntry,
    AuditLog,
    Decision,
    Effect,
    GovernedToolRegistry,
    Governor,
    PolicyEngine,
    RateLimiter,
    Rule,
    allow_tools,
    build_default_governor,
    build_demo_governor,
    deny_if_payload_contains,
    deny_tools,
    redact_secrets,
    require_approval_tools,
)
from orchestrakit.memory import (
    ConversationMemory,
    Document,
    HashingEmbedder,
    RAGRetriever,
    RetrievedChunk,
    VectorStore,
    chunk_text,
    grounded_answer,
)
from orchestrakit.obs import Span, Tracer, tracer
from orchestrakit.patterns import (
    ReActAgent,
    ReActResult,
    ReActStep,
    ReflectionAgent,
    ReflectionResult,
    ReflectionRound,
)
from orchestrakit.protocols import (
    A2A_PROTOCOL_VERSION,
    MCP_PROTOCOL_VERSION,
    A2AServer,
    AgentCard,
    AgentSkill,
    MCPServer,
)
from orchestrakit.runtime import (
    Assignment,
    CircuitBreaker,
    CircuitOpenError,
    Coordinator,
    CoordinatorResult,
    Job,
    JobQueue,
    JobStatus,
    Subagent,
    SubagentResult,
    Swarm,
    SwarmController,
    SwarmResult,
    Tier,
    WorkerResult,
    angle_planner,
    assess_tier,
    build_research_coordinator,
    build_research_swarm_controller,
    majority_vote,
    merge_result,
    resilient_gather,
)
from orchestrakit.skills import (
    LLMSkill,
    Skill,
    SkillContext,
    SkillRegistry,
    SkillResult,
    ToolSkill,
    default_skills,
)
from orchestrakit.tools import (
    IdempotencyStore,
    Tool,
    ToolError,
    ToolExecutionError,
    ToolInputError,
    ToolRegistry,
    ToolResult,
    ToolTimeoutError,
    calculator,
    default_tools,
    reverse,
    tool,
    word_count,
)

__version__ = "1.1.0"

__all__ = [
    "A2A_PROTOCOL_VERSION",
    "GENESIS_HASH",
    "MCP_PROTOCOL_VERSION",
    "SAFE_BUILTIN_TOOLS",
    "SENSITIVE_TOOLS",
    "A2AServer",
    "Action",
    # core (ch1)
    "Agent",
    "AgentCard",
    "AgentSkill",
    "ApprovalGate",
    "ApprovalRequest",
    "ApprovalStatus",
    "Assignment",
    "AuditEntry",
    "AuditLog",
    # evals (ch13)
    "Checkpoint",
    "CircuitBreaker",
    "CircuitOpenError",
    # autogen model (ch10)
    "ConversableAgent",
    # memory & RAG (ch12)
    "ConversationMemory",
    "ConversationResearchEngine",
    "ConversationResult",
    # runtime: multi-agent coordinator (ch6)
    "Coordinator",
    "CoordinatorResult",
    # crewai model (ch9)
    "Crew",
    "CrewAgent",
    "CrewOutput",
    "CrewResearchEngine",
    "CrewTask",
    "Decision",
    "Document",
    "EchoAgent",
    "EchoProvider",
    "Effect",
    "EvalCase",
    "EvalOutput",
    "EvalReport",
    "GemmaProvider",
    "GovernedToolRegistry",
    "Governor",
    "GroupChat",
    "HashingEmbedder",
    "IdempotencyStore",
    "Job",
    "JobQueue",
    "JobStatus",
    "LLMAgent",
    # llm layer (ch2)
    "LLMClient",
    "LLMError",
    "LLMProvider",
    "LLMResponse",
    "LLMSkill",
    "LLMTransientError",
    "LeadAgent",
    "LeadResult",
    # protocols (ch11)
    "MCPServer",
    "Message",
    "NativeGraphResearchEngine",
    # governance (ch15)
    "PolicyEngine",
    "RAGRetriever",
    "RateLimiter",
    # patterns (ch3)
    "ReActAgent",
    "ReActResult",
    "ReActStep",
    "ReflectionAgent",
    "ReflectionResult",
    "ReflectionRound",
    # engines: swappable workflow backends (ch8)
    "ResearchEngine",
    "ResearchOutcome",
    "RetrievedChunk",
    "Role",
    "Rule",
    "ScriptedProvider",
    # skills + lead agent (ch4)
    "Skill",
    "SkillContext",
    "SkillRegistry",
    "SkillResult",
    "Span",
    "StreamChunk",
    # runtime: subagents (ch5)
    "Subagent",
    "SubagentResult",
    # swarm + three-tier framework (ch7)
    "Swarm",
    "SwarmController",
    "SwarmResult",
    "Tier",
    # tools (ch3)
    "Tool",
    "ToolError",
    "ToolExecutionError",
    "ToolInputError",
    "ToolRegistry",
    "ToolResult",
    "ToolSkill",
    "ToolTimeoutError",
    # production: observability + jobs + recovery (ch14)
    "Tracer",
    "Usage",
    "VectorStore",
    "WorkerResult",
    "__version__",
    "allow_tools",
    "angle_planner",
    "assess_tier",
    "available_engines",
    "build_default_governor",
    "build_demo_governor",
    "build_gemma_client",
    "build_research_coordinator",
    "build_research_swarm_controller",
    "calculator",
    "chunk_text",
    "default_skills",
    "default_tools",
    "deny_if_payload_contains",
    "deny_tools",
    "estimate_cost",
    "get_engine",
    "grounded_answer",
    "majority_vote",
    "merge_result",
    "offline_engines",
    "redact_secrets",
    "require_approval_tools",
    "resilient_gather",
    "reverse",
    "run_suite",
    "tool",
    "tracer",
    "word_count",
]
