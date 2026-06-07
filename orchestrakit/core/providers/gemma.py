# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""GemmaProvider — a FREE, local LLM backend: Google's Gemma 4 served by Ollama.

Gemma 4 (released April 2026 under the Apache 2.0 license as open weights — the first Gemma
generation to do so) runs entirely on the
student's machine through Ollama, which exposes an OpenAI-compatible API at
``http://localhost:11434/v1``. Because Ollama speaks the same wire format as ``OpenAIProvider``,
Gemma support is a thin specialization: point ``base_url`` at the local server and use a dummy key
(Ollama ignores it). To use it:

    ollama pull gemma4        # the default E4B variant; or gemma4:e2b / :e4b / :12b / :26b / :31b

The learning track defaults to Gemma so students can build agents with a real model at zero cost.
Anyone can swap the model or endpoint — pass ``model=`` / ``base_url=`` — to use a different Ollama
tag, LM Studio, vLLM, or a hosted OpenAI-compatible API.

`build_gemma_client()` is the convenient entry point: it returns an `LLMClient` backed by Gemma, and
— so the offline, deterministic test suite and first-run experience never break — it transparently
falls back to the offline `EchoProvider` when no Ollama server is reachable.
"""

from __future__ import annotations

from typing import Any

from orchestrakit.core.llm import LLMClient
from orchestrakit.core.providers.echo import EchoProvider
from orchestrakit.core.providers.openai import OpenAIProvider

DEFAULT_BASE_URL = "http://localhost:11434/v1"  # Ollama's OpenAI-compatible endpoint
DEFAULT_MODEL = "gemma4"  # Ollama's default Gemma 4 tag (E4B)


class GemmaProvider(OpenAIProvider):
    """OpenAI-compatible provider pinned to a local Ollama serving Gemma 4.

    Ollama does not check the API key, so it defaults to a harmless placeholder — there is no secret
    to manage and nothing leaves the machine.
    """

    name = "gemma"

    def __init__(
        self,
        *,
        api_key: str | None = "ollama",
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 120.0,
    ) -> None:
        super().__init__(api_key=api_key or "ollama", base_url=base_url, timeout=timeout)


def _ollama_reachable(base_url: str, timeout: float = 1.5) -> bool:
    """True if an Ollama-style server answers at base_url (best-effort, never raises)."""
    try:
        import httpx
    except ImportError:
        return False
    try:
        # /v1/models is part of the OpenAI-compatible surface Ollama serves.
        r = httpx.get(f"{base_url.rstrip('/')}/models", timeout=timeout)
        return r.status_code < 500
    except Exception:
        return False


def build_gemma_client(
    *,
    model: str = DEFAULT_MODEL,
    base_url: str = DEFAULT_BASE_URL,
    fallback: bool = True,
    **client_kwargs: Any,
) -> LLMClient:
    """Return an `LLMClient` backed by Gemma 4 via Ollama.

    If no Ollama server is reachable and ``fallback`` is True (the default), return a client over the
    offline `EchoProvider` instead, so demos and the test suite run with no network and no model
    installed. Set ``fallback=False`` to require a live Gemma server (raising if absent).
    """
    if _ollama_reachable(base_url):
        return LLMClient(GemmaProvider(base_url=base_url), model=model, **client_kwargs)
    if fallback:
        return LLMClient(EchoProvider(), model="echo", **client_kwargs)
    raise RuntimeError(
        f"No Ollama server reachable at {base_url}. Start it with `ollama serve` and "
        f"`ollama pull {model}`, or pass fallback=True to use the offline echo model."
    )
