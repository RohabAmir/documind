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


def test_list_paginates_newest_first(client, org):
    ids = [upload(client).json()["id"] for _ in range(3)]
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


def test_list_rejects_invalid_pagination(client, org):
    base = "/api/v1/orgs/acme/documents"
    assert client.get(base, params={"limit": 0}).status_code == 422
    assert client.get(base, params={"limit": 101}).status_code == 422
    assert client.get(base, params={"offset": -1}).status_code == 422


def test_rejects_empty_and_binary(client, org):
    assert upload(client, text="   ").status_code == 422
    files = {"file": ("x.png", b"\x89PNG\r\n", "image/png")}
    assert client.post("/api/v1/orgs/acme/documents", files=files).status_code == 422


def test_tenant_isolation(client, org):
    client.post("/api/v1/orgs", json={"name": "Globex", "slug": "globex"})
    doc = upload(client).json()
    assert client.get(f"/api/v1/orgs/globex/documents/{doc['id']}").status_code == 404
    assert client.get("/api/v1/orgs/globex/documents").json()["items"] == []
