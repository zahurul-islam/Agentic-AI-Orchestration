# OrchestraKit · Chapter 12 — Memory & Context Engineering
# Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved.
"""An in-memory vector store — the long-term memory primitive behind RAG.

Add items (text + its embedding + metadata), then search by a query vector for the nearest items by
cosine similarity. This is the from-scratch version of what Pinecone / pgvector / Chroma do at
scale; for a single process and modest corpora, a list + cosine is genuinely all you need, and it
keeps the concept transparent. Swap in a real vector DB behind the same `add`/`search` shape when
you outgrow memory.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from orchestrakit.memory.embeddings import cosine


@dataclass(frozen=True, slots=True)
class StoredItem:
    id: str
    text: str
    vector: list[float]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SearchHit:
    item: StoredItem
    score: float


class VectorStore:
    def __init__(self) -> None:
        self._items: list[StoredItem] = []

    def __len__(self) -> int:
        return len(self._items)

    def add(self, item: StoredItem) -> None:
        self._items.append(item)

    def add_many(self, items: list[StoredItem]) -> None:
        self._items.extend(items)

    def search(self, query_vector: list[float], k: int = 3) -> list[SearchHit]:
        scored = [SearchHit(item, cosine(query_vector, item.vector)) for item in self._items]
        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[:k]
