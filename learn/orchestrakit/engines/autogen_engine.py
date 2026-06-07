# OrchestraKit · Chapter 10 — AutoGen Deep Dive
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Research-to-Report on REAL AutoGen / AG2, behind the same ResearchEngine interface.

Maps our flow onto AutoGen's conversational primitives: `AssistantAgent`s in a `GroupChat`, driven by
a `GroupChatManager`. AG2 (the community fork) exposes the same `autogen` import and API, so this
engine works with either.

Notes:
- Optional extra:  pip install "orchestrakit[autogen]"  (AutoGen pins Python versions; see pyproject).
- AutoGen needs a real model via an `llm_config` (OpenAI or **Azure OpenAI** — see below), so there
  is no offline echo path through the real library; the from-scratch `conversation` engine covers
  the tested offline case.
- Azure-friendly: pass an Azure `llm_config` (api_type="azure", base_url, api_version, deployment).
- The import is deferred to run(), so importing this module never requires autogen.
"""

from __future__ import annotations

import os

from orchestrakit.engines.base import ResearchOutcome


def default_llm_config() -> dict:
    """Build an AutoGen llm_config. Defaults to FREE local Gemma 4 via Ollama; env can override.

    - Default: Gemma 4 through Ollama's OpenAI-compatible endpoint (http://localhost:11434/v1) —
      no API key, no cost. Start it with `ollama serve` and `ollama pull gemma4`.
    - OpenAI: set OPENAI_API_KEY (and optionally ORK_MODEL) to use the hosted API instead.
    - Azure: set AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, AZURE_OPENAI_DEPLOYMENT,
      and (optionally) OPENAI_API_VERSION.
    """
    if os.environ.get("AZURE_OPENAI_ENDPOINT"):
        return {
            "config_list": [
                {
                    "model": os.environ.get("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini"),
                    "api_type": "azure",
                    "base_url": os.environ["AZURE_OPENAI_ENDPOINT"],
                    "api_key": os.environ.get("AZURE_OPENAI_API_KEY"),
                    "api_version": os.environ.get("OPENAI_API_VERSION", "2024-08-01-preview"),
                }
            ]
        }
    if os.environ.get("OPENAI_API_KEY"):
        return {
            "config_list": [
                {
                    "model": os.environ.get("ORK_MODEL", "gpt-4o-mini"),
                    "api_key": os.environ["OPENAI_API_KEY"],
                }
            ]
        }
    # Free default: local Gemma 4 via Ollama (OpenAI-compatible). `api_key` is ignored by Ollama.
    return {
        "config_list": [
            {
                "model": os.environ.get("ORK_MODEL", "gemma4"),
                "base_url": os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
                "api_key": "ollama",
                "api_type": "openai",
            }
        ]
    }


class AutoGenResearchEngine:
    name = "autogen"

    def __init__(self, *, llm_config: dict | None = None, max_round: int = 4) -> None:
        self.llm_config = llm_config
        self.max_round = max_round

    def run(self, topic: str) -> ResearchOutcome:
        import autogen  # deferred optional dependency

        llm_config = self.llm_config or default_llm_config()
        researcher = autogen.AssistantAgent(
            name="Researcher",
            llm_config=llm_config,
            system_message="Lay out key facts, developments, risks, and outlook as concise bullets.",
        )
        writer = autogen.AssistantAgent(
            name="Writer",
            llm_config=llm_config,
            system_message="Write a short structured report from the conversation, then say TERMINATE.",
        )
        user = autogen.UserProxyAgent(
            name="User",
            human_input_mode="NEVER",
            code_execution_config=False,
            is_termination_msg=lambda m: "TERMINATE" in (m.get("content") or ""),
        )

        group = autogen.GroupChat(
            agents=[user, researcher, writer], messages=[], max_round=self.max_round
        )
        manager = autogen.GroupChatManager(groupchat=group, llm_config=llm_config)
        user.initiate_chat(manager, message=f"Topic: {topic}")

        msgs = group.messages
        report = next((m["content"] for m in reversed(msgs) if m.get("name") == "Writer"), "")
        sections = [
            (m.get("name", ""), m.get("content", "")) for m in msgs if m.get("name") == "Researcher"
        ]
        return ResearchOutcome(
            topic=topic,
            report=report.replace("TERMINATE", "").strip(),
            sections=sections,
            engine=self.name,
            revisions=1,
        )
