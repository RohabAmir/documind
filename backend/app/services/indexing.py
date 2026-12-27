"""Chunk indexing: embed a document's chunks and keep the vectors in a VectorStore.

Each chunk is stored under a key derived from its document ID and position, so re-indexing a
document replaces its vectors in place and never touches another document's entries.
"""

from app.llm.embeddings import EmbeddingProvider
from app.services.vector_store import VectorStore


def chunk_key(document_id: int, position: int) -> str:
    return f"{document_id}:{position}"


def parse_chunk_key(key: str) -> tuple[int, int] | None:
    """Return ``(document_id, position)`` for a key made by ``chunk_key``, or None if malformed."""
    document_part, sep, position_part = key.partition(":")
    if not sep:
        return None
    try:
        return int(document_part), int(position_part)
    except ValueError:
        return None


def index_document_chunks(
    store: VectorStore,
    embedder: EmbeddingProvider,
    document_id: int,
    chunks: list[str],
) -> None:
    """Embed all chunks in one batch and upsert them under their position keys.

    Chunks already indexed under the same keys are replaced. Chunks beyond the new count are
    not removed; call ``remove_document_chunks`` with the old count first if the text shrank.
    """
    if not chunks:
        return
    vectors = embedder.embed(chunks)
    if len(vectors) != len(chunks):
        raise ValueError(f"embedder returned {len(vectors)} vectors for {len(chunks)} chunks")
    for position, vector in enumerate(vectors):
        store.upsert(chunk_key(document_id, position), vector)


def remove_document_chunks(store: VectorStore, document_id: int, chunk_count: int) -> None:
    """Remove the vectors for positions ``0 .. chunk_count - 1`` of one document."""
    for position in range(chunk_count):
        store.remove(chunk_key(document_id, position))
