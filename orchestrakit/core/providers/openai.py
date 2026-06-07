# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""OpenAIProvider — a real backend over the OpenAI-compatible Chat Completions API.

This talks to any endpoint that speaks the OpenAI wire format: OpenAI itself, Azure OpenAI, or a
local server like Ollama / vLLM / LM Studio (just point `base_url` at it). It is the first piece
of OrchestraKit that touches the network, so it is also where transient-failure handling becomes
real: timeouts, 429 rate limits, and 5xx responses are translated into `LLMTransientError` so the
`LLMClient` retry policy kicks in. Everything else (bad key, malformed request) fails fast.

`httpx` is imported lazily inside the methods, so the framework has no hard dependency on it
unless you actually instantiate this provider. The API key is read from the `OPENAI_API_KEY`
environment variable by default — never hardcode secrets.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator, Sequence
from typing import Any

from orchestrakit.core.llm import (
    LLMError,
    LLMProvider,
    LLMResponse,
    LLMTransientError,
    StreamChunk,
    Usage,
)
from orchestrakit.core.message import Message

_RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504}


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 60.0,
    ) -> None:
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise LLMError("OPENAI_API_KEY is not set; pass api_key= or set the env var.")
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    # --- wire format -----------------------------------------------------------------------
    @staticmethod
    def _to_wire(messages: Sequence[Message]) -> list[dict[str, str]]:
        out: list[dict[str, str]] = []
        for m in messages:
            entry = {"role": m.role.value, "content": m.content}
            if m.name:
                entry["name"] = m.name
            out.append(entry)
        return out

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def _payload(self, messages: Sequence[Message], model: str, options: dict[str, Any]) -> dict:
        return {"model": model, "messages": self._to_wire(messages), **options}

    # --- complete --------------------------------------------------------------------------
    def complete(self, messages: Sequence[Message], *, model: str, **options: Any) -> LLMResponse:
        import httpx  # lazy import

        payload = self._payload(messages, model, options)
        try:
            resp = httpx.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
                timeout=self.timeout,
            )
        except httpx.TimeoutException as e:
            raise LLMTransientError(f"request timed out: {e}") from e
        except httpx.HTTPError as e:
            raise LLMTransientError(f"connection error: {e}") from e

        if resp.status_code in _RETRYABLE_STATUS:
            raise LLMTransientError(f"retryable status {resp.status_code}: {resp.text[:200]}")
        if resp.status_code >= 400:
            raise LLMError(f"provider error {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        choice = data["choices"][0]
        usage = data.get("usage", {})
        return LLMResponse(
            content=choice["message"]["content"] or "",
            model=data.get("model", model),
            usage=Usage(
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
            ),
            finish_reason=choice.get("finish_reason", "stop"),
            raw=data,
        )

    # --- stream (Server-Sent Events) -------------------------------------------------------
    def stream(
        self, messages: Sequence[Message], *, model: str, **options: Any
    ) -> Iterator[StreamChunk]:
        import httpx  # lazy import

        payload = self._payload(messages, model, {**options, "stream": True})
        text_acc: list[str] = []
        try:
            with httpx.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
                timeout=self.timeout,
            ) as resp:
                if resp.status_code in _RETRYABLE_STATUS:
                    raise LLMTransientError(f"retryable status {resp.status_code}")
                if resp.status_code >= 400:
                    raise LLMError(f"provider error {resp.status_code}")
                for line in resp.iter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[len("data:") :].strip()
                    if data == "[DONE]":
                        break
                    delta = json.loads(data)["choices"][0]["delta"].get("content", "")
                    if delta:
                        text_acc.append(delta)
                        yield StreamChunk(delta=delta)
        except httpx.TimeoutException as e:
            raise LLMTransientError(f"stream timed out: {e}") from e
        except httpx.HTTPError as e:
            raise LLMTransientError(f"stream connection error: {e}") from e

        # The streaming endpoint does not return usage; estimate completion tokens from the text.
        from orchestrakit.core.tokens import count_message_tokens, count_tokens

        usage = Usage(
            prompt_tokens=count_message_tokens(m.content for m in messages),
            completion_tokens=count_tokens("".join(text_acc)),
        )
        yield StreamChunk(done=True, usage=usage)
