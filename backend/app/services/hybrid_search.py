"""Hybrid retrieval by reciprocal rank fusion (RRF).

Vector search and keyword search score on different scales, so their raw scores cannot be
compared. RRF ignores the scores and uses only each key's rank in each ranked list: a key scores
the sum of 1 / (k + rank) over every list it appears in. A chunk that ranks well in both lists
rises to the top, and k dampens the advantage of a single first place.

The functions take plain ordered key lists, so they work with SearchHit, KeywordHit or any other
ranked result by mapping hits to keys first.
"""

from collections.abc import Sequence
from dataclasses import dataclass

DEFAULT_RRF_K = 60


@dataclass(frozen=True)
class FusedHit:
    key: str
    score: float


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]],
    k: int = DEFAULT_RRF_K,
    limit: int = 10,
) -> list[FusedHit]:
    """Fuse ranked key lists, best first, into one list ordered by fused score.

    A key that appears more than once in one list counts only at its best (first) rank. Ties in
    fused score are broken by key so results are deterministic. Empty lists are allowed.
    """
    if k < 1:
        raise ValueError("k must be at least 1")
    if limit < 1:
        raise ValueError("limit must be at least 1")

    scores: dict[str, float] = {}
    for ranking in rankings:
        seen: set[str] = set()
        for position, key in enumerate(ranking, start=1):
            if key in seen:
                continue
            seen.add(key)
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + position)

    hits = [FusedHit(key=key, score=score) for key, score in scores.items()]
    hits.sort(key=lambda hit: (-hit.score, hit.key))
    return hits[:limit]
