# OrchestraKit · Chapter 10 — AutoGen Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Research-to-Report as a conversation (AutoGen's model), behind ResearchEngine.

A Researcher and a Writer share a transcript: the Researcher lays out findings, the Writer turns
them into a report. Both see the whole conversation. This is the AutoGen shape; contrast it with the
CrewAI pipeline (Ch.9) where context only flows forward.
"""

from __future__ import annotations

from orchestrakit.conversation.group_chat import ConversableAgent, GroupChat
from orchestrakit.engines.base import ResearchOutcome
from orchestrakit.runtime.research import default_client_factory


class ConversationResearchEngine:
    name = "conversation"

    def __init__(self, *, latency: float = 0.0, max_rounds: int = 2) -> None:
        self.make_client = default_client_factory(latency=latency)
        self.max_rounds = max_rounds

    def run(self, topic: str) -> ResearchOutcome:
        researcher = ConversableAgent(
            "Researcher",
            (
                "You are a researcher. Lay out the key facts, developments, risks, and outlook for the "
                "topic as concise bullets for a writer to use."
            ),
            self.make_client(),
        )
        writer = ConversableAgent(
            "Writer",
            (
                "You are a report writer. Using the conversation so far, write a short structured "
                "report with a title and sections."
            ),
            self.make_client(),
        )

        chat = GroupChat([researcher, writer], max_rounds=self.max_rounds)
        result = chat.run(f"Topic: {topic}")

        sections = [
            (m.name or "", m.content) for m in result.transcript if (m.name or "") == "Researcher"
        ]
        # The report is the last thing the Writer said.
        report = next(
            (m.content for m in reversed(result.transcript) if (m.name or "") == "Writer"),
            result.final,
        )
        return ResearchOutcome(
            topic=topic, report=report, sections=sections, engine=self.name, revisions=1
        )
