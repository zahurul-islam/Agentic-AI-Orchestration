# OrchestraKit · Chapters 8–10 — Framework engines (LangGraph / CrewAI / AutoGen)
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Swappable Research-to-Report engines, selectable by name.

get_engine("native_graph")   # OrchestraKit's from-scratch StateGraph (always available)
get_engine("langgraph")      # real LangGraph (needs the [langgraph] extra)
# ch9/ch10 register "crewai" and "autogen" here too.
"""

from __future__ import annotations

from orchestrakit.engines.base import ResearchEngine, ResearchOutcome
from orchestrakit.engines.conversation_engine import ConversationResearchEngine
from orchestrakit.engines.crew_engine import CrewResearchEngine
from orchestrakit.engines.native_graph import NativeGraphResearchEngine

# Always-available, offline engines.
_ENGINES = {
    "native_graph": NativeGraphResearchEngine,
    "native": NativeGraphResearchEngine,
    "graph": NativeGraphResearchEngine,
    "crew": CrewResearchEngine,
    "conversation": ConversationResearchEngine,
}

# Optional, real-framework engines — installed via extras, imported lazily.
_OPTIONAL = {
    "langgraph": ("orchestrakit.engines.langgraph_engine", "LangGraphResearchEngine"),
    "crewai": ("orchestrakit.engines.crewai_engine", "CrewAIResearchEngine"),
    "autogen": ("orchestrakit.engines.autogen_engine", "AutoGenResearchEngine"),
}


def available_engines() -> list[str]:
    return list(_ENGINES) + list(_OPTIONAL)


def offline_engines() -> list[str]:
    """Engines that run with no extra and no network — handy for tests and demos."""
    return ["native_graph", "crew", "conversation"]


def get_engine(name: str, **kwargs) -> ResearchEngine:
    if name in _ENGINES:
        return _ENGINES[name](**kwargs)
    if name in _OPTIONAL:
        import importlib

        module, cls = _OPTIONAL[name]
        return getattr(importlib.import_module(module), cls)(**kwargs)
    raise ValueError(f"unknown engine {name!r}; available: {available_engines()}")


__all__ = [
    "ConversationResearchEngine",
    "CrewResearchEngine",
    "NativeGraphResearchEngine",
    "ResearchEngine",
    "ResearchOutcome",
    "available_engines",
    "get_engine",
    "offline_engines",
]
