import pytest

from app.llm.embeddings import HashingEmbedder
from app.services.hybrid_search import DEFAULT_RRF_K, hybrid_search, reciprocal_rank_fusion
from app.services.indexing import chunk_key, index_document_chunks
from app.services.keyword_search import BM25Index
from app.services.vector_store import InMemoryVectorStore, SearchHit


def test_single_list_keeps_its_order():
    fused = reciprocal_rank_fusion([["a", "b", "c"]], limit=3)

    assert [hit.key for hit in fused] == ["a", "b", "c"]


def test_score_is_sum_of_reciprocal_ranks():
    fused = reciprocal_rank_fusion([["a", "b"], ["b", "a"]], k=60, limit=2)
    scores = {hit.key: hit.score for hit in fused}

    # a: rank 1 in one list, rank 2 in the other. b is the mirror image, so both tie.
    expected = 1 / 61 + 1 / 62
    assert scores["a"] == pytest.approx(expected)
    assert scores["b"] == pytest.approx(expected)


def test_key_found_by_both_retrievers_beats_key_found_by_one():
    vector_ranking = ["semantic-only", "shared"]
    keyword_ranking = ["shared", "keyword-only"]

    fused = reciprocal_rank_fusion([vector_ranking, keyword_ranking], limit=3)

    assert fused[0].key == "shared"


def test_consistent_mid_ranks_can_beat_a_single_first_place():
    # "top" is first in list one and absent from list two: 1/61.
    # "steady" is second in both lists: 1/62 + 1/62, which is larger.
    fused = reciprocal_rank_fusion([["top", "steady"], ["other", "steady"]], limit=3)

    assert fused[0].key == "steady"
    scores = {hit.key: hit.score for hit in fused}
    assert scores["steady"] == pytest.approx(2 / 62)
    assert scores["top"] == pytest.approx(1 / 61)


def test_duplicate_key_in_one_list_counts_only_at_its_best_rank():
    once = reciprocal_rank_fusion([["a", "b"]], limit=2)
    repeated = reciprocal_rank_fusion([["a", "b", "a"]], limit=2)

    assert {hit.key: hit.score for hit in once} == {hit.key: hit.score for hit in repeated}


def test_ties_are_broken_by_key():
    fused = reciprocal_rank_fusion([["zeta"], ["alpha"]], limit=2)

    assert [hit.key for hit in fused] == ["alpha", "zeta"]


def test_empty_inputs_return_no_hits():
    assert reciprocal_rank_fusion([]) == []
    assert reciprocal_rank_fusion([[], []]) == []


def test_limit_caps_the_number_of_hits():
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["d", "e"]], limit=2)

    assert len(fused) == 2


def test_default_k_is_the_conventional_sixty():
    assert DEFAULT_RRF_K == 60
    fused = reciprocal_rank_fusion([["a"]])

    assert fused[0].score == pytest.approx(1 / 61)


def test_larger_k_flattens_the_gap_between_ranks():
    steep = reciprocal_rank_fusion([["a", "b"]], k=1, limit=2)
    flat = reciprocal_rank_fusion([["a", "b"]], k=1000, limit=2)

    steep_gap = steep[0].score - steep[1].score
    flat_gap = flat[0].score - flat[1].score
    assert steep_gap > flat_gap > 0.0


@pytest.mark.parametrize("k", [0, -1])
def test_invalid_k_rejected(k):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], k=k)


@pytest.mark.parametrize("limit", [0, -3])
def test_invalid_limit_rejected(limit):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], limit=limit)


DIMENSIONS = 64


class FixedVectorStore:
    """Returns the same ranked keys for every query, so each retriever's input is known."""

    def __init__(self, keys: list[str]):
        self._keys = keys

    def upsert(self, key: str, vector: list[float]) -> None:
        raise NotImplementedError

    def remove(self, key: str) -> None:
        raise NotImplementedError

    def search(self, query: list[float], top_k: int, key_filter=None) -> list[SearchHit]:
        hits = [SearchHit(key=key, score=1.0 - i * 0.01) for i, key in enumerate(self._keys)]
        if key_filter is not None:
            hits = [hit for hit in hits if key_filter(hit.key)]
        return hits[:top_k]


def _index_chunks(chunks: list[str]):
    """Index the same chunks into a vector store and a keyword index, keyed identically."""
    embedder = HashingEmbedder(dimensions=DIMENSIONS)
    vectors = InMemoryVectorStore(dimensions=DIMENSIONS)
    keywords = BM25Index()
    index_document_chunks(vectors, embedder, document_id=1, chunks=chunks)
    for position, text in enumerate(chunks):
        keywords.add(chunk_key(1, position), text)
    return embedder, vectors, keywords


def test_hybrid_search_ranks_the_matching_chunk_first():
    chunks = [
        "refund policy for annual plans",
        "soil chemistry of alpine meadows",
        "annual billing and refund requests",
    ]
    embedder, vectors, keywords = _index_chunks(chunks)

    hits = hybrid_search(
        "refund policy", embedder=embedder, vectors=vectors, keywords=keywords, limit=3
    )

    assert hits[0].key == chunk_key(1, 0)


def test_keys_from_both_retrievers_are_fused_into_one_ranking():
    embedder = HashingEmbedder(dimensions=DIMENSIONS)
    vectors = FixedVectorStore(["semantic-only", "shared"])
    keywords = BM25Index()
    keywords.add("shared", "invoice refund")
    keywords.add("keyword-only", "refund refund refund")

    hits = hybrid_search("refund", embedder=embedder, vectors=vectors, keywords=keywords, limit=5)

    keys = [hit.key for hit in hits]
    assert set(keys) == {"semantic-only", "shared", "keyword-only"}
    assert keys[0] == "shared"


def test_empty_query_returns_no_hits():
    embedder, vectors, keywords = _index_chunks(["some indexed text"])

    assert hybrid_search("", embedder=embedder, vectors=vectors, keywords=keywords) == []
    assert hybrid_search("  !!  ", embedder=embedder, vectors=vectors, keywords=keywords) == []


def test_empty_indexes_return_no_hits():
    embedder = HashingEmbedder(dimensions=DIMENSIONS)
    vectors = InMemoryVectorStore(dimensions=DIMENSIONS)
    keywords = BM25Index()

    assert hybrid_search("anything", embedder=embedder, vectors=vectors, keywords=keywords) == []


def test_limit_caps_the_fused_results():
    embedder, vectors, keywords = _index_chunks(["alpha beta", "alpha gamma", "alpha delta"])

    hits = hybrid_search("alpha", embedder=embedder, vectors=vectors, keywords=keywords, limit=2)

    assert len(hits) == 2


def test_candidates_limit_each_retriever_before_fusion():
    embedder = HashingEmbedder(dimensions=DIMENSIONS)
    vectors = FixedVectorStore(["v1", "v2", "v3"])
    keywords = BM25Index()

    hits = hybrid_search(
        "nothing matches", embedder=embedder, vectors=vectors, keywords=keywords, candidates=2
    )

    assert [hit.key for hit in hits] == ["v1", "v2"]


def test_key_filter_hides_other_keys_from_both_retrievers():
    embedder = HashingEmbedder(dimensions=DIMENSIONS)
    vectors = FixedVectorStore(["mine-vector", "theirs-vector"])
    keywords = BM25Index()
    keywords.add("mine-keyword", "refund policy")
    keywords.add("theirs-keyword", "refund policy refund")

    def mine(key: str) -> bool:
        return key.startswith("mine")

    hits = hybrid_search(
        "refund",
        embedder=embedder,
        vectors=vectors,
        keywords=keywords,
        limit=5,
        key_filter=mine,
    )

    keys = {hit.key for hit in hits}
    assert keys == {"mine-vector", "mine-keyword"}


@pytest.mark.parametrize("kwargs", [{"limit": 0}, {"candidates": 0}])
def test_invalid_hybrid_bounds_rejected(kwargs):
    embedder, vectors, keywords = _index_chunks(["text"])

    with pytest.raises(ValueError):
        hybrid_search("text", embedder=embedder, vectors=vectors, keywords=keywords, **kwargs)
