# OrchestraKit · Chapter 9 — CrewAI Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""CrewAI's model, from scratch — role-playing agents running a task pipeline.

Where LangGraph (Chapter 8) thinks in *state graphs*, CrewAI thinks in *crews*: a roster of agents,
each with a rich persona (role / goal / backstory), executing an ordered list of **tasks**. By
default the process is **sequential** — task 1 runs, its output becomes context for task 2, and so
on down the line. It's a pipeline of specialists handing work forward.

That persona-and-task framing is CrewAI's whole appeal: it reads like staffing a team, which makes
prototyping fast. We rebuild the core here so the concept is concrete and testable offline; the real
`crewai` adapter (in `engines/crewai_engine.py`) maps onto the identical idea.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.llm_agent import LLMAgent


@dataclass(frozen=True, slots=True)
class CrewAgent:
    """A persona. In CrewAI the role/goal/backstory shape how the agent approaches its tasks."""

    role: str
    goal: str
    backstory: str = ""

    def system_prompt(self) -> str:
        parts = [f"You are {self.role}.", f"Your goal: {self.goal}."]
        if self.backstory:
            parts.append(f"Backstory: {self.backstory}")
        return " ".join(parts)


@dataclass(frozen=True, slots=True)
class CrewTask:
    """A unit of work assigned to an agent. Later tasks may receive earlier outputs as context."""

    description: str  # may contain {placeholders} filled from kickoff inputs
    agent: CrewAgent
    expected_output: str = ""
    uses_context: bool = True  # include prior task outputs in the prompt


@dataclass(frozen=True, slots=True)
class CrewOutput:
    final: str  # the last task's output
    task_outputs: list[tuple[str, str]] = field(default_factory=list)  # (role, output) in order
    tokens: int = 0


class Crew:
    """A roster of agents running an ordered task list (sequential process)."""

    def __init__(
        self,
        agents: list[CrewAgent],
        tasks: list[CrewTask],
        *,
        make_client: Callable[[], LLMClient],
        process: str = "sequential",
    ) -> None:
        if process != "sequential":
            raise NotImplementedError("only the sequential process is implemented from scratch")
        self.agents = agents
        self.tasks = tasks
        self.make_client = make_client
        self.process = process

    def kickoff(self, inputs: dict | None = None) -> CrewOutput:
        inputs = inputs or {}
        context: list[str] = []
        outputs: list[tuple[str, str]] = []
        tokens = 0

        for task in self.tasks:
            client = self.make_client()  # each agent gets its own client (isolation + accounting)
            agent = LLMAgent(task.agent.role, client, system_prompt=task.agent.system_prompt())

            prompt = task.description.format(**inputs)
            if task.uses_context and context:
                prompt += "\n\nContext from previous work:\n" + "\n".join(context)
            if task.expected_output:
                prompt += f"\n\nExpected output: {task.expected_output}"

            output = agent.step(prompt).content
            outputs.append((task.agent.role, output))
            context.append(f"[{task.agent.role}] {output}")
            tokens += client.total_usage.total_tokens

        return CrewOutput(
            final=outputs[-1][1] if outputs else "", task_outputs=outputs, tokens=tokens
        )
