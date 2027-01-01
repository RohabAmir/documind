import pytest

from app.llm.embeddings import HashingEmbedder
from app.models import Document, DocumentChunk, Organization
from app.services.hybrid_search import reciprocal_rank_fusion
from app.services.indexing import chunk_key, index_document_chunks
from app.services.organization_hybrid_search import (
    build_keyword_index,
    hybrid_search_organization,
)
from app.services.vector_store import InMemoryVectorStore


@pytest.fixture
def embedder():
    return HashingEmbedder(dimensions=64)


@pytest.fixture
def store(embedder):
    return InMemoryVectorStore(dimensions=embedder.dimensions)


def add_org(db_session, slug: str) -> Organization:
    org = Organization(name=slug.title(), slug=slug)
    db_session.add(org)
    db_session.commit()
    return org


def add_indexed_document(db_session, store, embedder, org_id: int, chunks: list[str]) -> Document:
    doc = Document(
        organization_id=org_id,
        title="doc",
        filename="doc.txt",
        content_type="text/plain",
        size_bytes=100,
        chunk_count=len(chunks),
    )
    db_session.add(doc)
    db_session.commit()
    db_session.refresh(doc)
    db_session.add_all(
        DocumentChunk(document_id=doc.id, position=i, content=text) for i, text in enumerate(chunks)
    )
    db_session.commit()
    index_document_chunks(store, embedder, doc.id, chunks)
    return doc


def search(db_session, store, embedder, org_id: int, query: str, top_k: int = 5):
    return hybrid_search_organization(
        db_session,
        organization_id=org_id,
        query=query,
        embedder=embedder,
        store=store,
        top_k=top_k,
    )


def test_best_chunk_ranks_first_with_fused_score(db_session, store, embedder):
    org = add_org(db_session, "acme")
    doc = add_indexed_document(
        db_session,
        store,
        embedder,
        org.id,
        ["invoice payment due next week", "the weather is sunny today"],
    )

    hits = search(db_session, store, embedder, org.id, "invoice payment")

    assert hits[0].document_id == doc.id
    assert hits[0].position == 0
    assert hits[0].content == "invoice payment due next week"
    scores = [hit.score for hit in hits]
    assert scores == sorted(scores, reverse=True)
    # The score is the reciprocal-rank-fusion score, not a cosine similarity.
    assert hits[0].score <= 2 / 61


def test_scores_match_reciprocal_rank_fusion_of_both_rankings(db_session, store, embedder):
    org = add_org(db_session, "acme")
    doc = add_indexed_document(
        db_session,
        store,
        embedder,
        org.id,
        ["refund policy for annual plans", "annual plan pricing tiers", "soil chemistry"],
    )
    query = "annual plan refund"

    hits = search(db_session, store, embedder, org.id, query)

    index = build_keyword_index(db_session, org.id)
    vector_keys = [
        hit.key
        for hit in store.search(embedder.embed([query])[0], top_k=50)
        if hit.key.startswith(f"{doc.id}:")
    ]
    keyword_keys = [hit.key for hit in index.search(query, limit=50)]
    expected = reciprocal_rank_fusion([vector_keys, keyword_keys], limit=5)
    assert [hit.position for hit in hits] == [int(item.key.split(":")[1]) for item in expected]
    assert [round(hit.score, 12) for hit in hits] == [round(item.score, 12) for item in expected]


def test_other_organizations_chunks_are_never_returned(db_session, store, embedder):
    acme = add_org(db_session, "acme")
    globex = add_org(db_session, "globex")
    add_indexed_document(db_session, store, embedder, globex.id, ["invoice payment due"])
    mine = add_indexed_document(db_session, store, embedder, acme.id, ["invoice payment late"])

    hits = search(db_session, store, embedder, acme.id, "invoice payment")

    assert [hit.document_id for hit in hits] == [mine.id]


def test_deleted_document_is_not_returned_even_if_its_vectors_remain(db_session, store, embedder):
    org = add_org(db_session, "acme")
    doc = add_indexed_document(db_session, store, embedder, org.id, ["invoice payment due"])
    db_session.delete(doc)
    db_session.commit()
    assert len(store) == 1

    assert search(db_session, store, embedder, org.id, "invoice payment") == []


def test_organization_without_documents_returns_no_hits(db_session, store, embedder):
    org = add_org(db_session, "acme")

    assert search(db_session, store, embedder, org.id, "invoice") == []


def test_query_without_word_tokens_returns_no_hits(db_session, store, embedder):
    org = add_org(db_session, "acme")
    add_indexed_document(db_session, store, embedder, org.id, ["invoice payment due"])

    assert search(db_session, store, embedder, org.id, "!!!") == []


def test_keyword_index_holds_only_the_organizations_live_chunks(db_session, store, embedder):
    acme = add_org(db_session, "acme")
    globex = add_org(db_session, "globex")
    mine = add_indexed_document(
        db_session, store, embedder, acme.id, ["invoice payment", "refund policy"]
    )
    add_indexed_document(db_session, store, embedder, globex.id, ["invoice payment"])

    index = build_keyword_index(db_session, acme.id)

    assert len(index) == 2
    keys = {hit.key for hit in index.search("invoice refund", limit=10)}
    assert keys == {chunk_key(mine.id, 0), chunk_key(mine.id, 1)}


def test_results_are_capped_at_top_k(db_session, store, embedder):
    org = add_org(db_session, "acme")
    add_indexed_document(
        db_session,
        store,
        embedder,
        org.id,
        [f"invoice payment number {i}" for i in range(6)],
    )

    assert len(search(db_session, store, embedder, org.id, "invoice payment", top_k=3)) == 3


@pytest.mark.parametrize("top_k", [0, -1])
def test_invalid_top_k_rejected(db_session, store, embedder, top_k):
    org = add_org(db_session, "acme")

    with pytest.raises(ValueError):
        search(db_session, store, embedder, org.id, "invoice", top_k=top_k)
