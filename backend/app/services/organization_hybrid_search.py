"""Organization-scoped hybrid search: vector and keyword retrieval fused by reciprocal rank fusion.

The keyword index is built per call from the organization's live chunks, so it never holds
another tenant's text and cannot return chunks of deleted documents. The vector side uses the
shared store with a key filter that keeps only this organization's live documents, applied before
the top-k cut. Both retrievers therefore see the same scope before fusion.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.llm.embeddings import EmbeddingProvider
from app.models import Document, DocumentChunk
from app.services.hybrid_search import hybrid_search
from app.services.indexing import chunk_key, parse_chunk_key
from app.services.keyword_search import BM25Index
from app.services.semantic_search import ChunkHit, chunks_for_scored_keys
from app.services.vector_store import VectorStore


def build_keyword_index(db: Session, organization_id: int) -> BM25Index:
    """Index the text of every chunk that belongs to one organization's documents.

    Chunks are keyed the same way as vectors (``document_id:position``), so keyword and vector
    hits line up for fusion.
    """
    rows = db.execute(
        select(DocumentChunk.document_id, DocumentChunk.position, DocumentChunk.content)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(Document.organization_id == organization_id)
        .order_by(DocumentChunk.document_id, DocumentChunk.position)
    ).all()
    index = BM25Index()
    for row in rows:
        index.add(chunk_key(row.document_id, row.position), row.content)
    return index


def hybrid_search_organization(
    db: Session,
    *,
    organization_id: int,
    query: str,
    embedder: EmbeddingProvider,
    store: VectorStore,
    top_k: int = 5,
) -> list[ChunkHit]:
    """Fused keyword and vector search over one organization, best first.

    ``score`` on each hit is the reciprocal-rank-fusion score, not a cosine similarity. A query
    with no word tokens returns no hits. Chunks whose row no longer exists are dropped.
    """
    if top_k < 1:
        raise ValueError("top_k must be at least 1")
    owned_ids = set(
        db.scalars(select(Document.id).where(Document.organization_id == organization_id))
    )
    if not owned_ids:
        return []

    def owned_key(key: str) -> bool:
        parsed = parse_chunk_key(key)
        return parsed is not None and parsed[0] in owned_ids

    fused = hybrid_search(
        query,
        embedder=embedder,
        vectors=store,
        keywords=build_keyword_index(db, organization_id),
        limit=top_k,
        key_filter=owned_key,
    )
    return chunks_for_scored_keys(db, [(hit.key, hit.score) for hit in fused])
