import math

import pytest

from app.llm.embeddings import HashingEmbedder
from app.services.vector_store import InMemoryVectorStore, VectorStore


def test_search_orders_hits_by_cosine_similarity():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("a", [1.0, 0.0])
    store.upsert("b", [0.0, 1.0])
    store.upsert("c", [1.0, 1.0])

    hits = store.search([1.0, 0.0], top_k=3)

    assert [hit.key for hit in hits] == ["a", "c", "b"]
    assert hits[0].score == pytest.approx(1.0)
    assert hits[1].score == pytest.approx(1 / math.sqrt(2))
    assert hits[2].score == pytest.approx(0.0)


def test_scores_do_not_depend_on_vector_length():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("short", [0.3, 0.4])
    store.upsert("scaled", [3.0, 4.0])

    hits = store.search([0.6, 0.8], top_k=2)

    assert all(hit.score == pytest.approx(1.0) for hit in hits)


def test_top_k_limits_the_number_of_hits():
    store = InMemoryVectorStore(dimensions=2)
    for i in range(5):
        store.upsert(f"v{i}", [1.0, float(i)])

    assert len(store.search([1.0, 0.0], top_k=2)) == 2


def test_top_k_larger_than_store_returns_everything():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("only", [1.0, 0.0])

    assert [hit.key for hit in store.search([1.0, 0.0], top_k=10)] == ["only"]


def test_ties_are_broken_by_key():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("zeta", [1.0, 0.0])
    store.upsert("alpha", [1.0, 0.0])

    assert [hit.key for hit in store.search([1.0, 0.0], top_k=2)] == ["alpha", "zeta"]


def test_upsert_replaces_the_existing_vector():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("doc", [1.0, 0.0])
    store.upsert("doc", [0.0, 1.0])

    assert len(store) == 1
    hits = store.search([0.0, 1.0], top_k=1)
    assert hits[0].key == "doc"
    assert hits[0].score == pytest.approx(1.0)


def test_remove_deletes_the_key_and_unknown_keys_are_ignored():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("doc", [1.0, 0.0])

    store.remove("doc")
    store.remove("never-added")

    assert len(store) == 0
    assert store.search([1.0, 0.0], top_k=5) == []


def test_zero_vector_scores_zero():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("empty", [0.0, 0.0])
    store.upsert("real", [1.0, 0.0])

    hits = store.search([1.0, 0.0], top_k=2)

    assert [(hit.key, hit.score) for hit in hits] == [("real", 1.0), ("empty", 0.0)]


def test_zero_query_scores_every_entry_zero():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("a", [1.0, 0.0])

    assert store.search([0.0, 0.0], top_k=1)[0].score == 0.0


def test_empty_store_returns_no_hits():
    assert InMemoryVectorStore(dimensions=3).search([1.0, 0.0, 0.0], top_k=5) == []


def test_upsert_rejects_wrong_dimensions():
    store = InMemoryVectorStore(dimensions=3)
    with pytest.raises(ValueError):
        store.upsert("doc", [1.0, 0.0])
    assert len(store) == 0


def test_search_rejects_wrong_dimensions():
    store = InMemoryVectorStore(dimensions=3)
    store.upsert("doc", [1.0, 0.0, 0.0])
    with pytest.raises(ValueError):
        store.search([1.0, 0.0], top_k=1)


@pytest.mark.parametrize("dimensions", [0, -1])
def test_invalid_dimensions_rejected(dimensions):
    with pytest.raises(ValueError):
        InMemoryVectorStore(dimensions=dimensions)


@pytest.mark.parametrize("top_k", [0, -3])
def test_invalid_top_k_rejected(top_k):
    store = InMemoryVectorStore(dimensions=2)
    with pytest.raises(ValueError):
        store.search([1.0, 0.0], top_k=top_k)


def test_stored_vector_is_copied_from_the_caller():
    store = InMemoryVectorStore(dimensions=2)
    vector = [1.0, 0.0]
    store.upsert("doc", vector)
    vector[0] = 0.0

    assert store.search([1.0, 0.0], top_k=1)[0].score == pytest.approx(1.0)


def test_retrieves_the_matching_text_with_the_hashing_embedder():
    embedder = HashingEmbedder(dimensions=512)
    corpus = {
        "refunds": "refund policy for annual plans",
        "soil": "soil chemistry and nitrogen levels",
        "billing": "invoices and billing address changes",
    }
    store = InMemoryVectorStore(dimensions=embedder.dimensions)
    for key, vector in zip(corpus, embedder.embed(list(corpus.values())), strict=True):
        store.upsert(key, vector)

    (query,) = embedder.embed(["how do annual plan refunds work"])
    hits = store.search(query, top_k=1)

    assert hits[0].key == "refunds"


def test_in_memory_store_satisfies_protocol():
    store: VectorStore = InMemoryVectorStore(dimensions=2)
    assert store.search([1.0, 0.0], top_k=1) == []


def test_key_filter_is_applied_before_the_top_k_cut():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("blocked", [1.0, 0.0])
    store.upsert("allowed-far", [0.0, 1.0])
    store.upsert("allowed-near", [1.0, 1.0])

    hits = store.search([1.0, 0.0], top_k=1, key_filter=lambda key: key.startswith("allowed"))

    assert [hit.key for hit in hits] == ["allowed-near"]


def test_key_filter_that_rejects_everything_returns_no_hits():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("doc", [1.0, 0.0])

    assert store.search([1.0, 0.0], top_k=5, key_filter=lambda key: False) == []


def test_no_key_filter_keeps_every_key():
    store = InMemoryVectorStore(dimensions=2)
    store.upsert("a", [1.0, 0.0])
    store.upsert("b", [0.0, 1.0])

    assert len(store.search([1.0, 0.0], top_k=5, key_filter=None)) == 2
