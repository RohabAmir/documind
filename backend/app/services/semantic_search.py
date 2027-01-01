"""Semantic search: embed a query and return the nearest indexed chunks by cosine similarity.

This is the service layer behind POST /orgs/{slug}/search. It knows nothing about HTTP. The
organization-scoped entry point, ``search_organization``, drops every hit that does not belong to
the caller's organization before returning, so the shared store never leaks across tenants.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.llm.embeddings import EmbeddingProvider
from app.models import Document, DocumentChunk
from app.services.indexing import parse_chunk_key
from app.services.keyword_search import tokenize
from app.services.vector_store import KeyFilter, SearchHit, VectorStore


@dataclass(frozen=True)
class ChunkHit:
    chunk_id: int
    document_id: int
    position: int
    content: str
    score: float


def semantic_search(
    query: str,
    *,
    embedder: EmbeddingProvider,
    store: VectorStore,
    top_k: int = 5,
    key_filter: KeyFilter | None = None,
) -> list[SearchHit]:
    """Return up to ``top_k`` hits for ``query``, best first, with cosine scores.

    ``key_filter``, when given, is applied inside the store before the top-k cut, so keys it
    rejects never take up result slots. A query with no word tokens (for example an empty
    string or only punctuation) returns no hits without calling the embedder, because its
    vector would carry no meaning.
    """
    if top_k < 1:
        raise ValueError("top_k must be at least 1")
    if not tokenize(query):
        return []
    query_vector = embedder.embed([query])[0]
    return store.search(query_vector, top_k=top_k, key_filter=key_filter)


def search_organization(
    db: Session,
    *,
    organization_id: int,
    query: str,
    embedder: EmbeddingProvider,
    store: VectorStore,
    top_k: int = 5,
) -> list[ChunkHit]:
    """Semantic search limited to the documents of one organization.

    The store is shared by every tenant, so the organization's live document IDs are loaded
    first and passed to the store as a key filter. Hits for other organizations, and for
    documents deleted after indexing, are rejected inside the store, before the top-k cut, so
    other tenants' hits never take up result slots and a page is full whenever this
    organization has enough matching chunks. Each surviving hit is mapped to its
    ``DocumentChunk`` row for the chunk id and content; a hit whose chunk row no longer exists
    is dropped too.
    """
    owned_ids = set(
        db.scalars(select(Document.id).where(Document.organization_id == organization_id))
    )
    if not owned_ids:
        return []

    def owned_key(key: str) -> bool:
        parsed = parse_chunk_key(key)
        return parsed is not None and parsed[0] in owned_ids

    hits = semantic_search(query, embedder=embedder, store=store, top_k=top_k, key_filter=owned_key)
    return chunks_for_scored_keys(db, [(hit.key, hit.score) for hit in hits])


def chunks_for_scored_keys(db: Session, scored: Sequence[tuple[str, float]]) -> list[ChunkHit]:
    """Map ``(chunk key, score)`` pairs, best first, to their ``DocumentChunk`` rows.

    Malformed keys and keys whose chunk row no longer exists are dropped, so the order and
    scores of the survivors are unchanged.
    """
    parsed: list[tuple[tuple[int, int], float]] = []
    for key, score in scored:
        location = parse_chunk_key(key)
        if location is not None:
            parsed.append((location, score))
    if not parsed:
        return []
    rows = db.execute(
        select(
            DocumentChunk.id,
            DocumentChunk.document_id,
            DocumentChunk.position,
            DocumentChunk.content,
        ).where(DocumentChunk.document_id.in_({document_id for (document_id, _), _ in parsed}))
    ).all()
    chunks_by_position = {(row.document_id, row.position): row for row in rows}
    result: list[ChunkHit] = []
    for (document_id, position), score in parsed:
        row = chunks_by_position.get((document_id, position))
        if row is None:
            continue
        result.append(
            ChunkHit(
                chunk_id=row.id,
                document_id=document_id,
                position=position,
                content=row.content,
                score=score,
            )
        )
    return result
