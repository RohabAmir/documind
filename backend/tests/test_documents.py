def upload(client, slug="acme", text="Hello world.\n\nSecond paragraph.", name="notes.md"):
    files = {"file": (name, text.encode(), "text/markdown")}
    return client.post(f"/api/v1/orgs/{slug}/documents", files=files)


def test_upload_list_get_chunks_delete(client, org):
    res = upload(client)
    assert res.status_code == 201
    doc = res.json()
    assert doc["title"] == "notes" and doc["status"] == "ready"

    assert len(client.get("/api/v1/orgs/acme/documents").json()) == 1
    detail = client.get(f"/api/v1/orgs/acme/documents/{doc['id']}").json()
    assert detail["chunk_count"] == 1
    chunks = client.get(f"/api/v1/orgs/acme/documents/{doc['id']}/chunks").json()
    assert "Second paragraph" in chunks[0]["content"]

    assert client.delete(f"/api/v1/orgs/acme/documents/{doc['id']}").status_code == 204
    assert client.get("/api/v1/orgs/acme/documents").json() == []


def test_rejects_empty_and_binary(client, org):
    assert upload(client, text="   ").status_code == 422
    files = {"file": ("x.png", b"\x89PNG\r\n", "image/png")}
    assert client.post("/api/v1/orgs/acme/documents", files=files).status_code == 422


def test_tenant_isolation(client, org):
    client.post("/api/v1/orgs", json={"name": "Globex", "slug": "globex"})
    doc = upload(client).json()
    assert client.get(f"/api/v1/orgs/globex/documents/{doc['id']}").status_code == 404
    assert client.get("/api/v1/orgs/globex/documents").json() == []
