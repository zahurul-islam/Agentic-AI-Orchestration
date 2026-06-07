# OrchestraKit · Chapter 9 — CrewAI Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Research-to-Report on the from-scratch Crew (CrewAI's model), behind ResearchEngine.

Compare the shape with the LangGraph engine (Chapter 8): there we declared a *graph*; here we staff a
*crew*. A researcher persona per angle plus a writer, run as a sequential task pipeline — each
researcher's finding becomes context for the writer. This reads like assembling a team, which is
exactly why CrewAI is fast to prototype with.
"""

from __future__ import annotations

from orchestrakit.crew.crew import Crew, CrewAgent, CrewTask
from orchestrakit.engines.base import ResearchOutcome
from orchestrakit.runtime.research import DEFAULT_ANGLES, default_client_factory


class CrewResearchEngine:
    name = "crew"

    def __init__(self, *, angles=DEFAULT_ANGLES, latency: float = 0.0) -> None:
        self.angles = list(angles)
        self.make_client = default_client_factory(latency=latency)

    def run(self, topic: str) -> ResearchOutcome:
        researchers = [
            CrewAgent(
                role=f"Researcher ({a})",
                goal=f"surface the key facts about '{a}'",
                backstory="A meticulous analyst who reports concise, sourced bullet points.",
            )
            for a in self.angles
        ]
        writer = CrewAgent(
            role="Report Writer",
            goal="synthesize the researchers' findings into a clear report",
            backstory="An editor who turns raw findings into a structured report.",
        )

        tasks = [
            CrewTask(
                description=f"Regarding '{{topic}}', investigate: {a}.",
                agent=r,
                expected_output="2-3 factual bullets",
                uses_context=False,
            )
            for a, r in zip(self.angles, researchers, strict=False)
        ]
        tasks.append(
            CrewTask(
                description="Write a short structured report on '{topic}' using the findings.",
                agent=writer,
                expected_output="a titled report with sections",
                uses_context=True,
            )
        )

        crew = Crew([*researchers, writer], tasks, make_client=self.make_client)
        out = crew.kickoff({"topic": topic})

        # Every task except the final writer task is a research "section".
        sections = [(role, text) for role, text in out.task_outputs[:-1]]
        return ResearchOutcome(
            topic=topic,
            report=out.final,
            sections=sections,
            engine=self.name,
            revisions=1,
            tokens=out.tokens,
        )
