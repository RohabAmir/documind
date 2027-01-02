from app.models import Document, DocumentChunk
from app.services.indexing import index_document_chunks


def add_indexed_document(client, db_session, org_id: int, chunks: list[str]) -> Document:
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
    store = client.app.state.vector_store
    index_document_chunks(store, client.app.state.embedder, doc.id, chunks)
    return doc


def search(client, slug: str, query: str, top_k: int = 5):
    return client.post(f"/api/v1/orgs/{slug}/search", json={"query": query, "top_k": top_k})


def test_unknown_org_returns_404(client):
    res = search(client, "nope", "invoice")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_empty_index_returns_no_items(client, org):
    res = search(client, org["slug"], "invoice")
    assert res.status_code == 200
    assert res.json() == {"items": []}


def test_returns_best_matching_chunks_first(client, db_session, org):
    doc = add_indexed_document(
        client,
        db_session,
        org["id"],
        ["invoice payment due next week", "the weather is sunny today"],
    )

    res = search(client, org["slug"], "invoice payment")

    assert res.status_code == 200
    items = res.json()["items"]
    assert items[0]["document_id"] == doc.id
    assert items[0]["position"] == 0
    scores = [item["score"] for item in items]
    assert scores == sorted(scores, reverse=True)


def test_items_include_chunk_id_and_content(client, db_session, org):
    doc = add_indexed_document(
        client,
        db_session,
        org["id"],
        ["invoice payment due next week", "the weather is sunny today"],
    )
    chunk = db_session.query(DocumentChunk).filter_by(document_id=doc.id, position=0).one()

    res = search(client, org["slug"], "invoice payment", top_k=1)

    item = res.json()["items"][0]
    assert set(item) == {"chunk_id", "document_id", "position", "content", "score"}
    assert item["chunk_id"] == chunk.id
    assert item["document_id"] == doc.id
    assert item["position"] == 0
    assert item["content"] == "invoice payment due next week"


def test_hits_without_a_chunk_row_are_dropped(client, db_session, org):
    doc = add_indexed_document(
        client,
        db_session,
        org["id"],
        ["invoice payment due", "invoice reminder sent"],
    )
    db_session.query(DocumentChunk).filter_by(document_id=doc.id, position=0).delete()
    db_session.commit()

    res = search(client, org["slug"], "invoice payment")

    assert [item["position"] for item in res.json()["items"]] == [1]


def test_hits_from_other_organizations_are_dropped(client, db_session, org):
    mine = add_indexed_document(client, db_session, org["id"], ["invoice payment due"])
    other_org = client.post("/api/v1/orgs", json={"name": "Globex", "slug": "globex"}).json()
    add_indexed_document(client, db_session, other_org["id"], ["invoice payment due"])

    res = search(client, org["slug"], "invoice payment")

    assert [item["document_id"] for item in res.json()["items"]] == [mine.id]


def test_other_organizations_cannot_take_up_top_k_slots(client, db_session, org):
    mine = add_indexed_document(client, db_session, org["id"], ["invoice payment due next week"])
    other_org = client.post("/api/v1/orgs", json={"name": "Globex", "slug": "globex"}).json()
    # The other tenant's chunk is an exact match, so it outranks ours for this query.
    add_indexed_document(client, db_session, other_org["id"], ["invoice payment"])

    res = search(client, org["slug"], "invoice payment", top_k=1)

    assert res.status_code == 200
    assert [item["document_id"] for item in res.json()["items"]] == [mine.id]


def test_deleted_document_hits_are_dropped(client, db_session, org):
    doc = add_indexed_document(client, db_session, org["id"], ["invoice payment due"])
    db_session.delete(doc)
    db_session.commit()

    res = search(client, org["slug"], "invoice payment")

    assert res.status_code == 200
    assert res.json() == {"items": []}


def test_top_k_limits_the_number_of_items(client, db_session, org):
    add_indexed_document(
        client,
        db_session,
        org["id"],
        ["invoice payment due", "invoice reminder sent", "invoice archived"],
    )

    res = search(client, org["slug"], "invoice", top_k=2)

    assert len(res.json()["items"]) == 2


def test_top_k_out_of_range_is_rejected(client, org):
    assert search(client, org["slug"], "invoice", top_k=0).status_code == 422
    assert search(client, org["slug"], "invoice", top_k=51).status_code == 422


def test_blank_query_is_rejected(client, org):
    res = client.post(f"/api/v1/orgs/{org['slug']}/search", json={"query": ""})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "validation_error"


def test_punctuation_only_query_returns_no_items(client, db_session, org):
    add_indexed_document(client, db_session, org["id"], ["invoice payment due"])

    res = search(client, org["slug"], "?!")

    assert res.status_code == 200
    assert res.json() == {"items": []}


def search_hybrid(client, slug: str, query: str, top_k: int = 5):
    return client.post(
        f"/api/v1/orgs/{slug}/search",
        json={"query": query, "top_k": top_k, "mode": "hybrid"},
    )


def test_mode_defaults_to_semantic_scores(client, db_session, org):
    add_indexed_document(client, db_session, org["id"], ["invoice payment due"])

    res = search(client, org["slug"], "invoice payment")

    # Cosine similarity of a matching chunk is well above any RRF score (max 2 / (60 + 1)).
    assert res.json()["items"][0]["score"] > 2 / 61


def test_hybrid_mode_returns_fused_hits_with_chunk_fields(client, db_session, org):
    doc = add_indexed_document(
        client,
        db_session,
        org["id"],
        ["invoice payment due next week", "the weather is sunny today"],
    )

    res = search_hybrid(client, org["slug"], "invoice payment")

    assert res.status_code == 200
    items = res.json()["items"]
    assert items[0]["document_id"] == doc.id
    assert items[0]["position"] == 0
    assert items[0]["content"] == "invoice payment due next week"
    assert set(items[0]) == {"chunk_id", "document_id", "position", "content", "score"}
    # RRF scores are sums of 1 / (60 + rank) over two rankings, so they never exceed 2 / 61.
    assert all(0 < item["score"] <= 2 / 61 for item in items)


def test_hybrid_mode_never_returns_other_organizations(client, db_session, org):
    mine = add_indexed_document(client, db_session, org["id"], ["invoice payment due"])
    other_org = client.post("/api/v1/orgs", json={"name": "Globex", "slug": "globex"}).json()
    add_indexed_document(client, db_session, other_org["id"], ["invoice payment due"])

    res = search_hybrid(client, org["slug"], "invoice payment")

    assert [item["document_id"] for item in res.json()["items"]] == [mine.id]


def test_hybrid_mode_drops_deleted_documents(client, db_session, org):
    doc = add_indexed_document(client, db_session, org["id"], ["invoice payment due"])
    db_session.delete(doc)
    db_session.commit()

    res = search_hybrid(client, org["slug"], "invoice payment")

    assert res.status_code == 200
    assert res.json() == {"items": []}


def test_hybrid_mode_unknown_org_returns_404(client):
    res = search_hybrid(client, "nope", "invoice")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_hybrid_mode_punctuation_only_query_returns_no_items(client, db_session, org):
    add_indexed_document(client, db_session, org["id"], ["invoice payment due"])

    res = search_hybrid(client, org["slug"], "?!")

    assert res.status_code == 200
    assert res.json() == {"items": []}


def test_unknown_mode_is_rejected(client, org):
    res = client.post(
        f"/api/v1/orgs/{org['slug']}/search",
        json={"query": "invoice", "mode": "fuzzy"},
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "validation_error"
