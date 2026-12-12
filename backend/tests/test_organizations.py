def test_create_and_list(client, org):
    assert org["slug"] == "acme"
    page = client.get("/api/v1/orgs").json()
    assert page["total"] == 1 and [o["slug"] for o in page["items"]] == ["acme"]


def test_list_paginates_oldest_first(client, org):
    for slug in ["globex", "initech"]:
        client.post("/api/v1/orgs", json={"name": slug.title(), "slug": slug})
    base = "/api/v1/orgs"

    page = client.get(base, params={"limit": 2, "offset": 0}).json()
    assert page["total"] == 3 and page["limit"] == 2 and page["offset"] == 0
    assert [o["slug"] for o in page["items"]] == ["acme", "globex"]

    page = client.get(base, params={"limit": 2, "offset": 2}).json()
    assert page["total"] == 3 and [o["slug"] for o in page["items"]] == ["initech"]

    page = client.get(base, params={"offset": 10}).json()
    assert page["total"] == 3 and page["items"] == []

    page = client.get(base).json()
    assert page["limit"] == 50 and page["offset"] == 0 and len(page["items"]) == 3


def test_list_rejects_invalid_pagination(client):
    base = "/api/v1/orgs"
    assert client.get(base, params={"limit": 0}).status_code == 422
    assert client.get(base, params={"limit": 101}).status_code == 422
    assert client.get(base, params={"offset": -1}).status_code == 422


def test_duplicate_slug_conflicts(client, org):
    res = client.post("/api/v1/orgs", json={"name": "Other", "slug": "acme"})
    assert res.status_code == 409


def test_invalid_slug_rejected(client):
    res = client.post("/api/v1/orgs", json={"name": "Bad", "slug": "Not A Slug"})
    assert res.status_code == 422


def test_unknown_org_404(client):
    assert client.get("/api/v1/orgs/nope").status_code == 404


def test_rename_organization_keeps_slug(client, org):
    res = client.patch("/api/v1/orgs/acme", json={"name": "Acme Corp"})
    assert res.status_code == 200
    body = res.json()
    assert body["name"] == "Acme Corp" and body["slug"] == "acme" and body["id"] == org["id"]
    assert client.get("/api/v1/orgs/acme").json()["name"] == "Acme Corp"


def test_rename_validates_name(client, org):
    assert client.patch("/api/v1/orgs/acme", json={"name": ""}).status_code == 422
    assert client.patch("/api/v1/orgs/acme", json={"name": "x" * 121}).status_code == 422
    assert client.patch("/api/v1/orgs/acme", json={}).status_code == 422
    assert client.get("/api/v1/orgs/acme").json()["name"] == "Acme"


def test_rename_unknown_org_404(client):
    res = client.patch("/api/v1/orgs/nope", json={"name": "Nope"})
    assert res.status_code == 404


def test_stats_empty_organization(client, org):
    res = client.get("/api/v1/orgs/acme/stats")
    assert res.status_code == 200
    assert res.json() == {"document_count": 0, "total_bytes": 0, "total_chunks": 0}


def test_stats_sum_documents_and_chunks(client, org):
    base = "/api/v1/orgs/acme/documents"
    client.post(base, files={"file": ("a.txt", b"x" * 30, "text/plain")})
    client.post(base, files={"file": ("b.txt", b"y" * 12, "text/plain")})

    stats = client.get("/api/v1/orgs/acme/stats").json()
    assert stats["document_count"] == 2
    assert stats["total_bytes"] == 42
    assert stats["total_chunks"] >= 2


def test_stats_are_scoped_to_the_organization(client, org):
    client.post("/api/v1/orgs", json={"name": "Globex", "slug": "globex"})
    client.post("/api/v1/orgs/globex/documents", files={"file": ("g.txt", b"g" * 50, "text/plain")})

    assert client.get("/api/v1/orgs/acme/stats").json()["document_count"] == 0
    stats = client.get("/api/v1/orgs/globex/stats").json()
    assert stats["document_count"] == 1 and stats["total_bytes"] == 50


def test_stats_unknown_org_404(client):
    assert client.get("/api/v1/orgs/nope/stats").status_code == 404
