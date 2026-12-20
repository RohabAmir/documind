"""Embedding provider abstraction.

Services depend on the EmbeddingProvider protocol, never on a vendor SDK. HashingEmbedder is a
deterministic, offline implementation for tests and local development: it needs no API key and
produces the same vector for the same text in every process.
"""

import hashlib
import math
import re
from typing import Protocol

_TOKEN_RE = re.compile(r"\w+")


class EmbeddingProvider(Protocol):
    @property
    def dimensions(self) -> int: ...

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashingEmbedder:
    """Bag-of-words feature hashing into a fixed number of buckets, L2-normalized.

    Tokens are hashed with BLAKE2b rather than the built-in hash(), which is salted per process.
    Empty or token-free text maps to the zero vector.
    """

    def __init__(self, dimensions: int = 256):
        if dimensions < 1:
            raise ValueError("dimensions must be at least 1")
        self._dimensions = dimensions

    @property
    def dimensions(self) -> int:
        return self._dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        vector = [0.0] * self._dimensions
        for token in _TOKEN_RE.findall(text.lower()):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            vector[int.from_bytes(digest, "big") % self._dimensions] += 1.0
        norm = math.sqrt(sum(v * v for v in vector))
        if norm == 0.0:
            return vector
        return [v / norm for v in vector]
