# OrchestraKit · Chapter 2 — LLM Fundamentals for Agents
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Token counting — a small, dependency-free estimator.

Real providers return *exact* token usage in their API response, and OrchestraKit always prefers
those exact numbers when they are available (see `LLMResponse.usage`). But agents frequently need
an estimate *before* sending a request — to decide whether the context fits the window, to trim
history, or to predict cost. For that we use a cheap heuristic instead of pulling in a heavyweight
tokenizer (and its model-specific vocabulary downloads).

The heuristic: modern BPE tokenizers average roughly 4 characters per token for English prose.
That is good enough for budgeting decisions and is exact-number-agnostic across providers. When
you need byte-perfect counts for a specific model, swap in that model's tokenizer behind
`count_tokens` — the rest of the framework only depends on this function's signature.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

# Words and standalone punctuation. A token is *roughly* a word-piece, so counting word-ish and
# punctuation chunks and nudging upward tracks real tokenizers better than a flat chars/4 on short
# strings while staying close on long ones.
_CHUNK = re.compile(r"\w+|[^\w\s]")

_CHARS_PER_TOKEN = 4.0


def count_tokens(text: str) -> int:
    """Estimate the number of tokens in `text`. Always returns >= 1 for non-empty input."""
    if not text:
        return 0
    by_chars = len(text) / _CHARS_PER_TOKEN
    by_chunks = len(_CHUNK.findall(text)) * 0.75  # word-pieces are usually < whole words
    return max(1, round(max(by_chars, by_chunks)))


def count_message_tokens(contents: Iterable[str]) -> int:
    """Estimate tokens for a sequence of message contents, with a small per-message overhead.

    Chat APIs add a few control tokens per message (role markers, separators). We approximate that
    with a flat +4 per message — the same ballpark OpenAI documents for its chat format.
    """
    total = 0
    for c in contents:
        total += count_tokens(c) + 4
    return total
