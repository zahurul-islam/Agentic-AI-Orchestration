# OrchestraKit · Chapter 9 — CrewAI Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Research-to-Report on REAL CrewAI, behind the same ResearchEngine interface.

This maps our flow onto the actual `crewai` library: `Agent` (role/goal/backstory), `Task`, and a
sequential `Crew`. The shape is intentionally the mirror image of `crew_engine.py` — that's the
proof that our from-scratch Crew captured CrewAI's model faithfully.

Notes:
- CrewAI is an optional extra:  pip install "orchestrakit[crewai]"  (requires Python <= 3.12,
  matching the chapter's pinned crewai==1.14.6).
- CrewAI drives a real model via LiteLLM, so this engine needs provider credentials (e.g.
  OPENAI_API_KEY) at run time — there is no offline echo path through the real library.
- The import is deferred to run(), so importing this module never requires crewai.
"""

from __future__ import annotations

from orchestrakit.engines.base import ResearchOutcome
from orchestrakit.runtime.research import DEFAULT_ANGLES


class CrewAIResearchEngine:
    name = "crewai"

    def __init__(self, *, angles=DEFAULT_ANGLES, model: str | None = None) -> None:
        self.angles = list(angles)
        self.model = model

    def run(self, topic: str) -> ResearchOutcome:
        from crewai import Agent, Crew, Process, Task  # deferred optional dependency

        researchers = [
            Agent(
                role=f"Researcher ({a})",
                goal=f"surface the key facts about {a}",
                backstory="A meticulous analyst who reports concise, sourced bullet points.",
                verbose=False,
                **({"llm": self.model} if self.model else {}),
            )
            for a in self.angles
        ]
        writer = Agent(
            role="Report Writer",
            goal="synthesize findings into a clear report",
            backstory="An editor who turns raw findings into a structured report.",
            verbose=False,
            **({"llm": self.model} if self.model else {}),
        )

        tasks = [
            Task(
                description=f"Regarding '{topic}', investigate: {a}.",
                expected_output="2-3 factual bullet points",
                agent=r,
            )
            for a, r in zip(self.angles, researchers, strict=False)
        ]
        tasks.append(
            Task(
                description=f"Write a short structured report on '{topic}' using the findings.",
                expected_output="a titled report with sections",
                agent=writer,
                context=tasks[:],
            )
        )

        crew = Crew(
            agents=[*researchers, writer], tasks=tasks, process=Process.sequential, verbose=False
        )
        result = crew.kickoff()

        report = getattr(result, "raw", str(result))
        sections = [(t.agent.role, getattr(t.output, "raw", "")) for t in tasks[:-1]]
        return ResearchOutcome(
            topic=topic, report=report, sections=sections, engine=self.name, revisions=1
        )
