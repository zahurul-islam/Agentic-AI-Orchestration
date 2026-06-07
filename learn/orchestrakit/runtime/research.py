# OrchestraKit · Chapter 6 — Multi-Agent Systems Fundamentals
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Default Coordinator wiring for the Research-to-Report app.

This turns the generic `Coordinator` into a concrete research team: a fixed set of research
*angles*, one isolated researcher per angle (run in parallel), and a writer that synthesizes their
findings into a report. Each worker gets its OWN client, so the workers are fully independent —
which is what lets them run concurrently.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.llm_agent import LLMAgent
from orchestrakit.core.message import Message
from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.runtime.coordinator import (
    Assignment,
    Coordinator,
    WorkerResult,
    angle_planner,
)
from orchestrakit.runtime.subagent import Subagent


def default_max_concurrency() -> int:
    """The per-replica concurrency cap — the real scaling knob, tuned to the provider quota.

    Read from ``ORK_MAX_CONCURRENCY`` (default 8). This is the env var deployments set in the
    Dockerfile / compose; it feeds the worker semaphore so raising it actually changes how many
    agents run at once on each replica.
    """
    return int(os.environ.get("ORK_MAX_CONCURRENCY", "8"))


DEFAULT_ANGLES = [
    "overview and key facts",
    "recent developments",
    "challenges and risks",
    "future outlook",
]


def default_client_factory(*, latency: float = 0.0) -> Callable[[], LLMClient]:
    """Return a factory that builds a fresh LLMClient per call.

    Uses OpenAI when OPENAI_API_KEY is set; otherwise the offline EchoProvider (with optional
    `latency` so demos can show parallel speedup)."""

    def make() -> LLMClient:
        if os.environ.get("OPENAI_API_KEY"):
            from orchestrakit.core.providers.openai import OpenAIProvider

            return LLMClient(
                OpenAIProvider(),
                model=os.environ.get("ORK_MODEL", "gpt-4o-mini"),
                default_options={"temperature": 0},
            )
        return LLMClient(EchoProvider(prefix="finding:", latency=latency), model="echo")

    return make


def llm_worker_factory(make_client: Callable[[], LLMClient]) -> Callable[[Assignment], Subagent]:
    def worker_for(assignment: Assignment) -> Subagent:
        client = make_client()  # fresh, isolated client per worker
        agent = LLMAgent(
            assignment.role,
            client,
            system_prompt=(
                f"You are a {assignment.role}. Investigate the subtask and report 2-3 concise, "
                "factual bullet points. Be specific."
            ),
        )
        return Subagent(assignment.role, agent, client=client)

    return worker_for


def llm_synthesizer(client: LLMClient) -> Callable[[str, list[WorkerResult]], str]:
    def synthesize(task: str, results: list[WorkerResult]) -> str:
        findings = "\n\n".join(f"## {r.role}\n{r.output}" for r in results)
        messages = [
            Message.system(
                "You are a report writer. Combine the findings into a short, well-structured "
                "report with a title and sections. Do not invent facts beyond the findings."
            ),
            Message.user(f"TOPIC: {task}\n\nFINDINGS:\n{findings}"),
        ]
        return client.complete(messages).content

    return synthesize


def build_research_coordinator(
    *,
    angles: Sequence[str] = DEFAULT_ANGLES,
    latency: float = 0.0,
    max_concurrency: int | None = None,
) -> Coordinator:
    if max_concurrency is None:
        max_concurrency = default_max_concurrency()
    make_client = default_client_factory(latency=latency)
    return Coordinator(
        planner=angle_planner(angles),
        worker_for=llm_worker_factory(make_client),
        synthesizer=llm_synthesizer(make_client()),
        max_concurrency=max_concurrency,
    )


def build_homogeneous_swarm(
    *,
    make_client: Callable[[], LLMClient],
    system_prompt: str,
    size: int = 5,
    max_concurrency: int = 8,
):
    """A swarm of identical workers, each with its own client, that attack the same task."""
    from orchestrakit.runtime.swarm import Swarm, majority_vote

    def worker_for(i: int) -> Subagent:
        client = make_client()
        agent = LLMAgent(f"swarm-{i}", client, system_prompt=system_prompt)
        return Subagent(f"swarm-{i}", agent, client=client)

    return Swarm(
        worker_for=worker_for, size=size, aggregator=majority_vote, max_concurrency=max_concurrency
    )


def build_research_swarm_controller(*, latency: float = 0.0, swarm_size: int = 5):
    """Wire the three tiers (LeadAgent / Coordinator / Swarm) into one escalating controller."""
    from orchestrakit.agents.lead import LeadAgent
    from orchestrakit.runtime.swarm import SwarmController
    from orchestrakit.skills import SkillRegistry, default_skills
    from orchestrakit.tools import ToolRegistry, default_tools

    make_client = default_client_factory(latency=latency)
    lead = LeadAgent(
        "lead", make_client(), SkillRegistry(default_skills()), tools=ToolRegistry(default_tools())
    )
    coordinator = build_research_coordinator(latency=latency)
    swarm = build_homogeneous_swarm(
        make_client=make_client,
        system_prompt=(
            "You are one of many independent researchers. Propose ONE concise "
            "candidate answer to the task."
        ),
        size=swarm_size,
    )
    return SwarmController(
        skill_handler=lambda t: lead.run(t).answer,
        team_handler=lambda t: coordinator.run_sync(t).answer,
        swarm_handler=lambda t: swarm.run_sync(t).answer,
    )
