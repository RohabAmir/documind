def test_create_and_list(client, org):
    assert org["slug"] == "acme"
    assert [o["slug"] for o in client.get("/api/v1/orgs").json()] == ["acme"]


def test_duplicate_slug_conflicts(client, org):
    res = client.post("/api/v1/orgs", json={"name": "Other", "slug": "acme"})
    assert res.status_code == 409


def test_invalid_slug_rejected(client):
    res = client.post("/api/v1/orgs", json={"name": "Bad", "slug": "Not A Slug"})
    assert res.status_code == 422


def test_unknown_org_404(client):
    assert client.get("/api/v1/orgs/nope").status_code == 404
