# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""The LLM layer — a provider-agnostic client every later chapter depends on.

The design goal is *one* interface that agents code against, with providers (OpenAI, a local
model, an offline fake) swappable underneath. The client adds the cross-cutting concerns you do
NOT want scattered across every agent:

    - retries with exponential backoff *plus jitter* for transient failures,
    - token accounting (cumulative usage + cost estimate),
    - a uniform streaming API.

Agents never import a provider directly. They are handed an `LLMClient`, call `.complete(...)` or
`.stream(...)`, and get back a normalized `LLMResponse`. Swapping providers — or pointing tests at
the offline `EchoProvider` — changes one line of wiring and nothing else.
"""

from __future__ import annotations

import random
import time
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

from orchestrakit.core.message import Message

# --------------------------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------------------------


class LLMError(Exception):
    """Base class for all LLM failures."""


class LLMTransientError(LLMError):
    """A retryable failure: timeout, rate limit (429), 5xx, connection reset.

    Providers raise this for anything the client should retry. Non-transient problems (bad API
    key, malformed request, content filter) raise plain `LLMError` and fail fast.
    """


# --------------------------------------------------------------------------------------------
# Value types
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Usage:
    """Token counts for one or more calls. Immutable; accumulate with `+`."""

    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def __add__(self, other: Usage) -> Usage:
        return Usage(
            self.prompt_tokens + other.prompt_tokens,
            self.completion_tokens + other.completion_tokens,
        )

    def __sub__(self, other: Usage) -> Usage:
        """Delta between two cumulative readings — used to measure one subagent's cost."""
        return Usage(
            self.prompt_tokens - other.prompt_tokens,
            self.completion_tokens - other.completion_tokens,
        )


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """A normalized completion, identical in shape no matter which provider produced it."""

    content: str
    model: str
    usage: Usage = field(default_factory=Usage)
    finish_reason: str = "stop"
    raw: Any = None  # the provider's untouched payload, for debugging

    def as_message(self, name: str | None = None) -> Message:
        """Convert to an assistant Message so it drops straight into agent history."""
        return Message.assistant(self.content, name=name)


@dataclass(frozen=True, slots=True)
class StreamChunk:
    """One piece of a streamed response. The final chunk carries `done=True` and the `usage`."""

    delta: str = ""
    done: bool = False
    usage: Usage | None = None


# --------------------------------------------------------------------------------------------
# Provider interface
# --------------------------------------------------------------------------------------------


class LLMProvider(ABC):
    """A backend that can turn messages into a completion. Subclasses do the provider-specific work."""

    name: str = "provider"

    @abstractmethod
    def complete(self, messages: Sequence[Message], *, model: str, **options: Any) -> LLMResponse:
        """Return a full completion. Raise `LLMTransientError` for retryable failures."""
        raise NotImplementedError

    def stream(
        self, messages: Sequence[Message], *, model: str, **options: Any
    ) -> Iterator[StreamChunk]:
        """Yield the completion in pieces.

        Default implementation: providers without native streaming get a one-shot 'stream' for
        free by wrapping `complete`. Native-streaming providers override this.
        """
        resp = self.complete(messages, model=model, **options)
        yield StreamChunk(delta=resp.content)
        yield StreamChunk(done=True, usage=resp.usage)


# --------------------------------------------------------------------------------------------
# Cost table (USD per 1K tokens). Override per deployment; used for budgeting + Chapter 13 evals.
# --------------------------------------------------------------------------------------------

PRICES: dict[str, tuple[float, float]] = {
    # model: (input_per_1k, output_per_1k)
    "echo": (0.0, 0.0),
    "gpt-4o": (0.0025, 0.01),
    "gpt-4o-mini": (0.00015, 0.0006),
}


def estimate_cost(model: str, usage: Usage) -> float:
    in_rate, out_rate = PRICES.get(model, (0.0, 0.0))
    return (usage.prompt_tokens / 1000) * in_rate + (usage.completion_tokens / 1000) * out_rate


# --------------------------------------------------------------------------------------------
# The client
# --------------------------------------------------------------------------------------------


class LLMClient:
    """Wraps a provider with retries, token accounting, and a uniform streaming API."""

    def __init__(
        self,
        provider: LLMProvider,
        *,
        model: str,
        retries: int = 2,
        backoff_base: float = 0.5,
        max_backoff: float = 8.0,
        default_options: dict[str, Any] | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.provider = provider
        self.model = model
        self.retries = retries
        self.backoff_base = backoff_base
        self.max_backoff = max_backoff
        self.default_options = default_options or {"temperature": 0.7}
        self._sleep = sleep  # injectable so tests don't actually wait
        # accounting
        self.total_usage = Usage()
        self.total_cost = 0.0
        self.call_count = 0

    # --- helpers -----------------------------------------------------------------------
    def _opts(self, overrides: dict[str, Any]) -> dict[str, Any]:
        return {**self.default_options, **overrides}

    def _record(self, usage: Usage) -> None:
        self.total_usage = self.total_usage + usage
        self.total_cost += estimate_cost(self.model, usage)
        self.call_count += 1

    def _with_retries(self, fn: Callable[[], Any]) -> Any:
        attempt = 0
        while True:
            try:
                return fn()
            except LLMTransientError:
                if attempt >= self.retries:
                    raise
                # Exponential backoff with equal jitter. Without jitter, many concurrent agents
                # all retry a 429 in lockstep and re-spike the provider (thundering herd); the
                # random factor de-synchronizes them. See the AWS "Exponential Backoff And Jitter"
                # guidance for full vs. equal jitter trade-offs.
                ceiling = min(self.backoff_base * (2**attempt), self.max_backoff)
                delay = ceiling * random.uniform(0.5, 1.0)
                self._sleep(delay)
                attempt += 1

    # --- public API --------------------------------------------------------------------
    def complete(self, messages: Sequence[Message], **options: Any) -> LLMResponse:
        """Get a full completion, retrying transient failures and recording usage."""
        opts = self._opts(options)
        resp: LLMResponse = self._with_retries(
            lambda: self.provider.complete(messages, model=self.model, **opts)
        )
        self._record(resp.usage)
        return resp

    def stream(self, messages: Sequence[Message], **options: Any) -> Iterator[StreamChunk]:
        """Stream a completion. Usage is recorded when the final chunk arrives.

        Note: the retry policy applies to *establishing* the stream. A failure mid-stream is not
        silently re-run (that would duplicate already-emitted text); it surfaces to the caller.
        """
        opts = self._opts(options)
        stream = self._with_retries(
            lambda: iter(self.provider.stream(messages, model=self.model, **opts))
        )
        for chunk in stream:
            if chunk.done and chunk.usage is not None:
                self._record(chunk.usage)
            yield chunk

    def reset_accounting(self) -> None:
        self.total_usage = Usage()
        self.total_cost = 0.0
        self.call_count = 0

    def __repr__(self) -> str:
        return (
            f"<LLMClient model={self.model!r} provider={self.provider.name!r} "
            f"calls={self.call_count} tokens={self.total_usage.total_tokens} "
            f"cost=${self.total_cost:.4f}>"
        )
