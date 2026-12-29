import pytest

from app.llm.embeddings import HashingEmbedder
from app.services.indexing import chunk_key, index_document_chunks
from app.services.semantic_search import semantic_search
from app.services.vector_store import InMemoryVectorStore


class RecordingEmbedder:
    """Records every embed call so tests can check when the query is embedded."""

    def __init__(self, dimensions: int = 64):
        self._inner = HashingEmbedder(dimensions=dimensions)
        self.calls: list[list[str]] = []

    @property
    def dimensions(self) -> int:
        return self._inner.dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return self._inner.embed(texts)


def _indexed_store(embedder: HashingEmbedder) -> InMemoryVectorStore:
    store = InMemoryVectorStore(dimensions=embedder.dimensions)
    index_document_chunks(
        store,
        embedder,
        document_id=1,
        chunks=["refund policy for annual plans", "soil chemistry of alpine meadows"],
    )
    index_document_chunks(store, embedder, document_id=2, chunks=["annual plan pricing tiers"])
    return store


def test_best_matching_chunk_ranks_first():
    embedder = HashingEmbedder(dimensions=64)
    store = _indexed_store(embedder)

    hits = semantic_search("refund policy", embedder=embedder, store=store, top_k=3)

    assert hits[0].key == chunk_key(1, 0)


def test_exact_chunk_text_scores_one():
    embedder = HashingEmbedder(dimensions=64)
    store = _indexed_store(embedder)

    hits = semantic_search(
        "soil chemistry of alpine meadows", embedder=embedder, store=store, top_k=1
    )

    assert hits[0].key == chunk_key(1, 1)
    assert hits[0].score == pytest.approx(1.0)


def test_top_k_limits_the_number_of_hits():
    embedder = HashingEmbedder(dimensions=64)
    store = _indexed_store(embedder)

    assert len(semantic_search("annual plans", embedder=embedder, store=store, top_k=2)) == 2


def test_top_k_larger_than_index_returns_everything():
    embedder = HashingEmbedder(dimensions=64)
    store = _indexed_store(embedder)

    hits = semantic_search("annual plans", embedder=embedder, store=store, top_k=50)

    assert len(hits) == 3


def test_query_is_embedded_once_in_its_own_batch():
    embedder = RecordingEmbedder()
    store = _indexed_store(embedder)
    embedder.calls.clear()

    semantic_search("refund policy", embedder=embedder, store=store)

    assert embedder.calls == [["refund policy"]]


def test_empty_store_returns_no_hits():
    embedder = HashingEmbedder(dimensions=64)
    store = InMemoryVectorStore(dimensions=64)

    assert semantic_search("anything at all", embedder=embedder, store=store) == []


@pytest.mark.parametrize("query", ["", "   ", "?!..."])
def test_query_without_word_tokens_returns_nothing_without_embedding(query):
    embedder = RecordingEmbedder()
    store = _indexed_store(embedder)
    embedder.calls.clear()

    assert semantic_search(query, embedder=embedder, store=store) == []
    assert embedder.calls == []


def test_key_filter_limits_hits_before_top_k():
    embedder = HashingEmbedder(dimensions=64)
    store = _indexed_store(embedder)

    # Document 1 holds the best match for "refund policy", but only document 2 is allowed.
    hits = semantic_search(
        "refund policy",
        embedder=embedder,
        store=store,
        top_k=1,
        key_filter=lambda key: key.startswith("2:"),
    )

    assert [hit.key for hit in hits] == [chunk_key(2, 0)]


def test_top_k_below_one_is_rejected():
    embedder = HashingEmbedder(dimensions=64)
    store = _indexed_store(embedder)

    with pytest.raises(ValueError):
        semantic_search("refund policy", embedder=embedder, store=store, top_k=0)
