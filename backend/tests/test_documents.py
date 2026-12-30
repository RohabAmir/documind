import hashlib

from app.services.indexing import chunk_key, index_document_chunks


def upload(client, slug="acme", text="Hello world.\n\nSecond paragraph.", name="notes.md"):
    files = {"file": (name, text.encode(), "text/markdown")}
    return client.post(f"/api/v1/orgs/{slug}/documents", files=files)


def test_upload_list_get_chunks_delete(client, org):
    res = upload(client)
    assert res.status_code == 201
    doc = res.json()
    assert doc["title"] == "notes" and doc["status"] == "ready"

    page = client.get("/api/v1/orgs/acme/documents").json()
    assert page["total"] == 1 and [d["id"] for d in page["items"]] == [doc["id"]]
    detail = client.get(f"/api/v1/orgs/acme/documents/{doc['id']}").json()
    assert detail["chunk_count"] == 1
    chunks = client.get(f"/api/v1/orgs/acme/documents/{doc['id']}/chunks").json()
    assert "Second paragraph" in chunks[0]["content"]

    assert client.delete(f"/api/v1/orgs/acme/documents/{doc['id']}").status_code == 204
    assert client.get("/api/v1/orgs/acme/documents").json()["items"] == []


def test_delete_removes_only_that_documents_vectors(client, org):
    long_text = "\n\n".join(f"Paragraph {i}. " + "filler words " * 120 for i in range(4))
    doc_a = upload(client, text=long_text, name="a.md").json()
    doc_b = upload(client, text="A second, unrelated note.", name="b.md").json()
    store = client.app.state.vector_store
    embedder = client.app.state.embedder
    chunks_a = client.get(f"/api/v1/orgs/acme/documents/{doc_a['id']}/chunks").json()
    assert len(chunks_a) > 1  # the removal must cover more than one position
    index_document_chunks(store, embedder, doc_a["id"], [c["content"] for c in chunks_a])
    index_document_chunks(store, embedder, doc_b["id"], ["A second, unrelated note."])
    assert len(store) == len(chunks_a) + 1

    res = client.delete(f"/api/v1/orgs/acme/documents/{doc_a['id']}")

    assert res.status_code == 204
    assert len(store) == 1
    query = embedder.embed(["anything"])[0]
    assert [hit.key for hit in store.search(query, top_k=10)] == [chunk_key(doc_b["id"], 0)]


def test_list_paginates_newest_first(client, org):
    ids = [upload(client, text=f"Doc {i}.").json()["id"] for i in range(3)]
    base = "/api/v1/orgs/acme/documents"

    page = client.get(base, params={"limit": 2, "offset": 0}).json()
    assert page["total"] == 3 and page["limit"] == 2 and page["offset"] == 0
    assert [d["id"] for d in page["items"]] == [ids[2], ids[1]]

    page = client.get(base, params={"limit": 2, "offset": 2}).json()
    assert page["total"] == 3 and [d["id"] for d in page["items"]] == [ids[0]]

    page = client.get(base, params={"offset": 10}).json()
    assert page["total"] == 3 and page["items"] == []

    page = client.get(base).json()
    assert page["limit"] == 50 and page["offset"] == 0 and len(page["items"]) == 3


def test_list_sorts_by_title_size_and_created_at(client, org):
    base = "/api/v1/orgs/acme/documents"
    specs = [("Charlie", b"x" * 30), ("alpha", b"x" * 10), ("Bravo", b"x" * 20)]
    ids = []
    for title, content in specs:
        files = {"file": ("a.txt", content, "text/plain")}
        ids.append(client.post(base, files=files, data={"title": title}).json()["id"])

    def titles(**params):
        return [d["title"] for d in client.get(base, params=params).json()["items"]]

    # Default: newest first, as before.
    assert titles() == ["Bravo", "alpha", "Charlie"]
    assert titles(sort="created_at", order="asc") == ["Charlie", "alpha", "Bravo"]
    # Title sorting is by the stored string, so the order is case-sensitive.
    assert titles(sort="title", order="asc") == ["Bravo", "Charlie", "alpha"]
    assert titles(sort="title", order="desc") == ["alpha", "Charlie", "Bravo"]
    assert titles(sort="size_bytes", order="asc") == ["alpha", "Bravo", "Charlie"]
    assert titles(sort="size_bytes", order="desc") == ["Charlie", "Bravo", "alpha"]


def test_sort_pages_do_not_overlap(client, org):
    base = "/api/v1/orgs/acme/documents"
    for i in range(5):  # identical sizes force ties on the sort column
        files = {"file": ("a.txt", f"same size {i}".encode(), "text/plain")}
        client.post(base, files=files)

    seen = []
    for offset in (0, 2, 4):
        page = client.get(
            base, params={"sort": "size_bytes", "order": "asc", "limit": 2, "offset": offset}
        ).json()
        seen += [d["id"] for d in page["items"]]
    assert len(seen) == 5 and len(set(seen)) == 5


def test_list_rejects_unknown_sort_or_order(client, org):
    base = "/api/v1/orgs/acme/documents"
    assert client.get(base, params={"sort": "filename"}).status_code == 422
    assert client.get(base, params={"order": "sideways"}).status_code == 422


def test_list_searches_titles_case_insensitively(client, org):
    base = "/api/v1/orgs/acme/documents"
    for i, title in enumerate(["Quarterly Report", "quarterly notes", "Budget"]):
        files = {"file": ("a.txt", f"some text {i}".encode(), "text/plain")}
        client.post(base, files=files, data={"title": title})

    page = client.get(base, params={"search": "QUARTERLY"}).json()
    assert page["total"] == 2
    assert sorted(d["title"] for d in page["items"]) == ["Quarterly Report", "quarterly notes"]

    page = client.get(base, params={"search": "bud"}).json()
    assert page["total"] == 1 and page["items"][0]["title"] == "Budget"

    assert client.get(base, params={"search": "nothing-matches"}).json()["total"] == 0


def test_search_treats_wildcards_literally_and_ignores_blank(client, org):
    base = "/api/v1/orgs/acme/documents"
    for i, title in enumerate(["100% done", "snake_case", "plain"]):
        files = {"file": ("a.txt", f"some text {i}".encode(), "text/plain")}
        client.post(base, files=files, data={"title": title})

    assert client.get(base, params={"search": "%"}).json()["total"] == 1
    assert client.get(base, params={"search": "_"}).json()["total"] == 1
    assert client.get(base, params={"search": "   "}).json()["total"] == 3
    assert client.get(base, params={"search": ""}).json()["total"] == 3


def test_search_combines_with_pagination(client, org):
    base = "/api/v1/orgs/acme/documents"
    for i in range(3):
        files = {"file": ("a.txt", f"some text {i}".encode(), "text/plain")}
        client.post(base, files=files, data={"title": f"report {i}"})
    client.post(base, files={"file": ("a.txt", b"x", "text/plain")}, data={"title": "other"})

    page = client.get(base, params={"search": "report", "limit": 2, "offset": 2}).json()
    assert page["total"] == 3 and page["limit"] == 2 and page["offset"] == 2
    assert [d["title"] for d in page["items"]] == ["report 0"]


def test_search_is_tenant_scoped(client, org):
    client.post("/api/v1/orgs", json={"name": "Globex", "slug": "globex"})
    upload(client)  # "notes" in acme
    page = client.get("/api/v1/orgs/globex/documents", params={"search": "notes"}).json()
    assert page["total"] == 0 and page["items"] == []


def test_list_rejects_invalid_pagination(client, org):
    base = "/api/v1/orgs/acme/documents"
    assert client.get(base, params={"limit": 0}).status_code == 422
    assert client.get(base, params={"limit": 101}).status_code == 422
    assert client.get(base, params={"offset": -1}).status_code == 422


def test_rejects_empty_and_binary(client, org):
    assert upload(client, text="   ").status_code == 422
    files = {"file": ("x.png", b"\x89PNG\r\n", "image/png")}
    assert client.post("/api/v1/orgs/acme/documents", files=files).status_code == 422


def test_rename_document_changes_title_only(client, org):
    doc = upload(client).json()
    base = f"/api/v1/orgs/acme/documents/{doc['id']}"

    res = client.patch(base, json={"title": "Renamed"})
    assert res.status_code == 200
    body = res.json()
    assert body["title"] == "Renamed" and body["id"] == doc["id"]
    assert body["filename"] == doc["filename"] and body["size_bytes"] == doc["size_bytes"]

    assert client.get(base).json()["title"] == "Renamed"
    assert client.get("/api/v1/orgs/acme/documents").json()["items"][0]["title"] == "Renamed"


def test_rename_document_validates_title(client, org):
    doc = upload(client).json()
    base = f"/api/v1/orgs/acme/documents/{doc['id']}"

    assert client.patch(base, json={"title": ""}).status_code == 422
    assert client.patch(base, json={"title": "x" * 256}).status_code == 422
    assert client.patch(base, json={}).status_code == 422
    assert client.get(base).json()["title"] == "notes"


def test_rename_document_unknown_or_foreign_404(client, org):
    client.post("/api/v1/orgs", json={"name": "Globex", "slug": "globex"})
    doc = upload(client).json()
    assert client.patch("/api/v1/orgs/acme/documents/9999", json={"title": "X"}).status_code == 404
    res = client.patch(f"/api/v1/orgs/globex/documents/{doc['id']}", json={"title": "X"})
    assert res.status_code == 404
    assert client.get(f"/api/v1/orgs/acme/documents/{doc['id']}").json()["title"] == "notes"


def test_tenant_isolation(client, org):
    client.post("/api/v1/orgs", json={"name": "Globex", "slug": "globex"})
    doc = upload(client).json()
    assert client.get(f"/api/v1/orgs/globex/documents/{doc['id']}").status_code == 404
    assert client.get("/api/v1/orgs/globex/documents").json()["items"] == []


def test_upload_stores_sha256_of_the_bytes(client, org, db_session):
    from app.models import Document

    text = "Hashed content.\n"
    doc_id = upload(client, text=text).json()["id"]

    stored = db_session.get(Document, doc_id)
    assert stored.content_hash == hashlib.sha256(text.encode()).hexdigest()


def test_duplicate_content_in_same_org_is_rejected_with_409(client, org):
    base = "/api/v1/orgs/acme/documents"
    assert upload(client, text="Same bytes.", name="first.txt").status_code == 201

    # Different filename and title, identical bytes: still a duplicate.
    files = {"file": ("second.txt", b"Same bytes.", "text/plain")}
    res = client.post(base, files=files, data={"title": "Other title"})
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "conflict"

    assert client.get(base).json()["total"] == 1


def test_upload_stores_char_and_chunk_counts(client, org, db_session):
    from app.models import Document

    # Two paragraphs, each well under the chunk size, so they form one chunk.
    text = "Hello world.\n\nSecond paragraph."
    doc_id = upload(client, text=text).json()["id"]

    stored = db_session.get(Document, doc_id)
    assert stored.char_count == len(text)
    assert stored.chunk_count == len(stored.chunks) == 1


def test_chunk_count_matches_stored_chunks_for_long_text(client, org, db_session):
    from app.models import Document

    text = ("word " * 1000).strip()  # far larger than one chunk
    doc_id = upload(client, text=text).json()["id"]

    stored = db_session.get(Document, doc_id)
    assert stored.char_count == len(text)
    assert stored.chunk_count > 1
    assert stored.chunk_count == len(stored.chunks)


def test_same_content_is_allowed_in_another_org(client, org):
    client.post("/api/v1/orgs", json={"name": "Beta", "slug": "beta"})
    assert upload(client, text="Shared text.", slug="acme").status_code == 201
    assert upload(client, text="Shared text.", slug="beta").status_code == 201
