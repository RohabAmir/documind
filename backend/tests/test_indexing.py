import pytest

from app.llm.embeddings import HashingEmbedder
from app.services.indexing import chunk_key, index_document_chunks, remove_document_chunks
from app.services.vector_store import InMemoryVectorStore


class RecordingEmbedder:
    """Counts embed calls so tests can assert the batch is sent in one request."""

    def __init__(self, dimensions: int = 64):
        self._inner = HashingEmbedder(dimensions=dimensions)
        self.calls: list[list[str]] = []

    @property
    def dimensions(self) -> int:
        return self._inner.dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return self._inner.embed(texts)


class ShortEmbedder(RecordingEmbedder):
    def embed(self, texts: list[str]) -> list[list[float]]:
        return super().embed(texts)[:-1]


def test_chunk_keys_combine_document_and_position():
    assert chunk_key(7, 0) == "7:0"
    assert chunk_key(7, 12) == "7:12"


def test_each_chunk_is_found_by_its_own_text():
    store = InMemoryVectorStore(dimensions=64)
    embedder = HashingEmbedder(dimensions=64)
    chunks = ["refund policy for annual plans", "soil chemistry of alpine meadows"]

    index_document_chunks(store, embedder, document_id=1, chunks=chunks)

    query = embedder.embed(["refund policy for annual plans"])[0]
    assert store.search(query, top_k=1)[0].key == chunk_key(1, 0)


def test_all_chunks_are_embedded_in_one_batch():
    embedder = RecordingEmbedder()
    store = InMemoryVectorStore(dimensions=64)

    index_document_chunks(store, embedder, document_id=1, chunks=["a", "b", "c"])

    assert embedder.calls == [["a", "b", "c"]]
    assert len(store) == 3


def test_reindexing_replaces_existing_vectors():
    store = InMemoryVectorStore(dimensions=64)
    embedder = HashingEmbedder(dimensions=64)
    index_document_chunks(store, embedder, document_id=1, chunks=["old text here"])

    index_document_chunks(store, embedder, document_id=1, chunks=["brand new words"])

    assert len(store) == 1
    query = embedder.embed(["brand new words"])[0]
    assert store.search(query, top_k=1)[0].score == pytest.approx(1.0)


def test_other_documents_are_not_touched():
    store = InMemoryVectorStore(dimensions=64)
    embedder = HashingEmbedder(dimensions=64)
    index_document_chunks(store, embedder, document_id=1, chunks=["first document"])
    index_document_chunks(store, embedder, document_id=2, chunks=["second document"])

    index_document_chunks(store, embedder, document_id=2, chunks=["second, rewritten"])

    assert len(store) == 2
    assert chunk_key(1, 0) in {hit.key for hit in store.search([1.0] + [0.0] * 63, top_k=5)}


def test_empty_chunk_list_does_not_call_the_embedder():
    embedder = RecordingEmbedder()
    store = InMemoryVectorStore(dimensions=64)

    index_document_chunks(store, embedder, document_id=1, chunks=[])

    assert embedder.calls == []
    assert len(store) == 0


def test_embedder_returning_wrong_count_is_rejected():
    store = InMemoryVectorStore(dimensions=64)

    with pytest.raises(ValueError):
        index_document_chunks(store, ShortEmbedder(), document_id=1, chunks=["a", "b"])
    assert len(store) == 0


def test_remove_deletes_only_the_given_positions():
    store = InMemoryVectorStore(dimensions=64)
    embedder = HashingEmbedder(dimensions=64)
    index_document_chunks(store, embedder, document_id=1, chunks=["one", "two", "three"])
    index_document_chunks(store, embedder, document_id=2, chunks=["four"])

    remove_document_chunks(store, document_id=1, chunk_count=3)

    assert len(store) == 1
    assert [hit.key for hit in store.search([1.0] + [0.0] * 63, top_k=5)] == [chunk_key(2, 0)]


def test_removing_unindexed_chunks_is_a_noop():
    store = InMemoryVectorStore(dimensions=64)

    remove_document_chunks(store, document_id=9, chunk_count=4)

    assert len(store) == 0
