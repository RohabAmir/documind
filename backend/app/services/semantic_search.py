"""Semantic search: embed a query and return the nearest indexed chunks by cosine similarity.

This is the service layer behind POST /orgs/{slug}/search. It knows nothing about HTTP. The
organization-scoped entry point, ``search_organization``, drops every hit that does not belong to
the caller's organization before returning, so the shared store never leaks across tenants.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.llm.embeddings import EmbeddingProvider
from app.models import Document
from app.services.indexing import parse_chunk_key
from app.services.keyword_search import tokenize
from app.services.vector_store import SearchHit, VectorStore


@dataclass(frozen=True)
class ChunkHit:
    document_id: int
    position: int
    score: float


def semantic_search(
    query: str,
    *,
    embedder: EmbeddingProvider,
    store: VectorStore,
    top_k: int = 5,
) -> list[SearchHit]:
    """Return up to ``top_k`` hits for ``query``, best first, with cosine scores.

    A query with no word tokens (for example an empty string or only punctuation) returns no
    hits without calling the embedder, because its vector would carry no meaning.
    """
    if top_k < 1:
        raise ValueError("top_k must be at least 1")
    if not tokenize(query):
        return []
    query_vector = embedder.embed([query])[0]
    return store.search(query_vector, top_k=top_k)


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

    The store is shared by every tenant, so hits are checked against the organization's document
    IDs before they are returned. Hits for other organizations, and for documents that were
    deleted after indexing, are dropped. Filtering happens after the top-k cut, so a page can
    hold fewer than ``top_k`` hits when other tenants rank higher.
    """
    hits = semantic_search(query, embedder=embedder, store=store, top_k=top_k)
    parsed = [(parse_chunk_key(hit.key), hit.score) for hit in hits]
    candidate_ids = {key[0] for key, _ in parsed if key is not None}
    if not candidate_ids:
        return []
    owned_ids = set(
        db.scalars(
            select(Document.id).where(
                Document.organization_id == organization_id,
                Document.id.in_(candidate_ids),
            )
        )
    )
    return [
        ChunkHit(document_id=key[0], position=key[1], score=score)
        for key, score in parsed
        if key is not None and key[0] in owned_ids
    ]
