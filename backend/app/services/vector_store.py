"""Vector store abstraction for retrieval.

Services depend on the VectorStore protocol, so a pgvector-backed store can replace the in-memory
one later without touching callers. InMemoryVectorStore is the reference behaviour for tests and
local development: it keeps vectors in a dict and scores every entry with exact cosine similarity.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

KeyFilter = Callable[[str], bool]


@dataclass(frozen=True)
class SearchHit:
    key: str
    score: float


class VectorStore(Protocol):
    def upsert(self, key: str, vector: list[float]) -> None: ...

    def remove(self, key: str) -> None: ...

    def search(
        self, query: list[float], top_k: int, key_filter: KeyFilter | None = None
    ) -> list[SearchHit]:
        """Return the best ``top_k`` hits whose keys pass ``key_filter``.

        The filter runs before the top-k cut, so rejected keys never take up result slots.
        """
        ...


class InMemoryVectorStore:
    """Exact cosine-similarity search over vectors of one fixed dimensionality.

    Upserting an existing key replaces its vector. Removing an unknown key is a no-op. A zero
    vector has no direction, so it scores 0.0 against everything. Hits are ordered by score
    descending, with ties broken by key so results are deterministic. A ``key_filter``, when
    given, is applied before the top-k cut.
    """

    def __init__(self, dimensions: int):
        if dimensions < 1:
            raise ValueError("dimensions must be at least 1")
        self._dimensions = dimensions
        self._vectors: dict[str, list[float]] = {}

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def __len__(self) -> int:
        return len(self._vectors)

    def upsert(self, key: str, vector: list[float]) -> None:
        self._check_dimensions(vector)
        self._vectors[key] = list(vector)

    def remove(self, key: str) -> None:
        self._vectors.pop(key, None)

    def search(
        self, query: list[float], top_k: int, key_filter: KeyFilter | None = None
    ) -> list[SearchHit]:
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        self._check_dimensions(query)
        hits = [
            SearchHit(key=key, score=_cosine(query, vector))
            for key, vector in self._vectors.items()
            if key_filter is None or key_filter(key)
        ]
        hits.sort(key=lambda hit: (-hit.score, hit.key))
        return hits[:top_k]

    def _check_dimensions(self, vector: list[float]) -> None:
        if len(vector) != self._dimensions:
            raise ValueError(
                f"expected a vector of {self._dimensions} dimensions, got {len(vector)}"
            )


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)
