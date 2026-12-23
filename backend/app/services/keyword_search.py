"""Keyword retrieval with BM25 over chunk text.

Complements the vector store: exact terms such as product codes, names or error strings often
rank well here even when an embedding would miss them. BM25Index is in-memory and pure Python.
Only chunks that share at least one term with the query are scored, and hits are ordered by
score descending, with ties broken by key so results are deterministic.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

_TOKEN = re.compile(r"\w+")


@dataclass(frozen=True)
class KeywordHit:
    key: str
    score: float


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class BM25Index:
    """Okapi BM25 ranking with the usual k1 (term-frequency saturation) and b (length) knobs.

    Adding an existing key raises, so callers must not index the same chunk twice. An empty
    query, or a query with no terms present in the index, returns no hits.
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        if k1 < 0.0:
            raise ValueError("k1 must be non-negative")
        if not 0.0 <= b <= 1.0:
            raise ValueError("b must be between 0 and 1")
        self._k1 = k1
        self._b = b
        self._term_counts: dict[str, Counter[str]] = {}
        self._doc_freq: Counter[str] = Counter()
        self._total_length = 0

    def __len__(self) -> int:
        return len(self._term_counts)

    def add(self, key: str, text: str) -> None:
        if key in self._term_counts:
            raise ValueError(f"key already indexed: {key}")
        tokens = tokenize(text)
        counts = Counter(tokens)
        self._term_counts[key] = counts
        self._total_length += len(tokens)
        self._doc_freq.update(counts.keys())

    def search(self, query: str, limit: int = 10) -> list[KeywordHit]:
        if limit < 1:
            raise ValueError("limit must be at least 1")
        terms = set(tokenize(query))
        if not terms or not self._term_counts:
            return []

        doc_count = len(self._term_counts)
        # If every indexed chunk is empty the average is 0. Any non-zero value is fine then,
        # because no query term can match.
        avg_length = (self._total_length / doc_count) or 1.0
        hits: list[KeywordHit] = []
        for key, counts in self._term_counts.items():
            length = sum(counts.values())
            length_norm = self._k1 * (1.0 - self._b + self._b * length / avg_length)
            score = 0.0
            for term in terms:
                frequency = counts.get(term, 0)
                if frequency == 0:
                    continue
                doc_freq = self._doc_freq[term]
                idf = math.log(1.0 + (doc_count - doc_freq + 0.5) / (doc_freq + 0.5))
                score += idf * frequency * (self._k1 + 1.0) / (frequency + length_norm)
            if score > 0.0:
                hits.append(KeywordHit(key=key, score=score))

        hits.sort(key=lambda hit: (-hit.score, hit.key))
        return hits[:limit]
