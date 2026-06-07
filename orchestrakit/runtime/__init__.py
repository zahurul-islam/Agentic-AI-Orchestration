# OrchestraKit · Chapters 5–7 & 14 — Subagents, Coordinator, Swarm & Production runtime
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Runtime: orchestration machinery — subagents, and the multi-agent Coordinator."""

from __future__ import annotations

from orchestrakit.runtime.coordinator import (
    Assignment,
    Coordinator,
    CoordinatorResult,
    WorkerResult,
    angle_planner,
)
from orchestrakit.runtime.jobs import Job, JobQueue, JobStatus
from orchestrakit.runtime.recovery import CircuitBreaker, CircuitOpenError, resilient_gather
from orchestrakit.runtime.research import (
    build_homogeneous_swarm,
    build_research_coordinator,
    build_research_swarm_controller,
)
from orchestrakit.runtime.subagent import Subagent, SubagentResult, merge_result
from orchestrakit.runtime.swarm import (
    Swarm,
    SwarmController,
    SwarmResult,
    Tier,
    assess_tier,
    majority_vote,
)

__all__ = [
    "Assignment",
    "CircuitBreaker",
    "CircuitOpenError",
    "Coordinator",
    "CoordinatorResult",
    "Job",
    # production (ch14)
    "JobQueue",
    "JobStatus",
    "Subagent",
    "SubagentResult",
    # swarm (ch7)
    "Swarm",
    "SwarmController",
    "SwarmResult",
    "Tier",
    "WorkerResult",
    "angle_planner",
    "assess_tier",
    "build_homogeneous_swarm",
    "build_research_coordinator",
    "build_research_swarm_controller",
    "majority_vote",
    "merge_result",
    "resilient_gather",
]
