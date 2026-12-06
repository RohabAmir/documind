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
