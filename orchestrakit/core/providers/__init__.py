# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""LLM providers. Import the offline one freely; the OpenAI one is imported lazily so the
framework has no hard dependency on httpx unless you actually use a real provider."""

from __future__ import annotations

from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.core.providers.gemma import GemmaProvider, build_gemma_client
from orchestrakit.core.providers.scripted import ScriptedProvider

__all__ = ["EchoProvider", "GemmaProvider", "ScriptedProvider", "build_gemma_client"]
