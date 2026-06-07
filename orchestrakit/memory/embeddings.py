# OrchestraKit · Chapter 12 — Memory & Context Engineering
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""Embeddings — turning text into vectors so we can measure semantic similarity.

A vector store needs an *embedder*: a function from text to a fixed-length vector, such that similar
texts land near each other. Production systems call an embedding model (OpenAI, Cohere, a local
model). For a runnable, deterministic, offline book we ship a `HashingEmbedder`: a classic
*feature-hashing* bag-of-words embedding. It is not semantic — it captures lexical overlap, not
meaning — but it is dependency-free, stable across processes (we hash with md5, never Python's
salted `hash()`), and good enough to demonstrate retrieval ranking and to test it deterministically.

Swap in `OpenAIEmbedder` (or any `Embedder`) for real semantic search; the vector store and RAG
retriever depend only on the `Embedder` protocol, not on how the vectors are produced.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol, runtime_checkable

_TOKEN = re.compile(r"[a-z0-9]+")


@runtime_checkable
class Embedder(Protocol):
    dim: int

    def embed(self, text: str) -> list[float]: ...


class HashingEmbedder:
    """Deterministic, offline feature-hashing embedder (lexical, not semantic)."""

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def _bucket(self, token: str) -> int:
        return int(hashlib.md5(token.encode()).hexdigest(), 16) % self.dim

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for tok in _TOKEN.findall(text.lower()):
            vec[self._bucket(tok)] += 1.0
        return _l2_normalize(vec)


class OpenAIEmbedder:
    """Real semantic embeddings via an OpenAI-compatible API. Optional; needs httpx + a key."""

    def __init__(
        self,
        *,
        model: str = "text-embedding-3-small",
        dim: int = 1536,
        api_key: str | None = None,
        base_url: str = "https://api.openai.com/v1",
    ) -> None:
        import os

        self.model = model
        self.dim = dim
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self.base_url = base_url.rstrip("/")

    def embed(self, text: str) -> list[float]:  # pragma: no cover - needs network + key
        import httpx

        resp = httpx.post(
            f"{self.base_url}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "input": text},
            timeout=30.0,
        )
        resp.raise_for_status()
        return resp.json()["data"][0]["embedding"]


def _l2_normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [v / norm for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    """Cosine similarity. Inputs need not be normalized."""
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)
