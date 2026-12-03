from fastapi.testclient import TestClient

from app.main import create_app


def _assert_error(res, status: int, code: str) -> dict:
    assert res.status_code == status
    body = res.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "request_id"}
    assert body["error"]["code"] == code
    assert body["error"]["request_id"] == res.headers["x-request-id"]
    return body["error"]


def test_unknown_route_uses_error_body(client):
    res = client.get("/api/v1/does-not-exist", headers={"X-Request-ID": "trace-1"})
    error = _assert_error(res, 404, "not_found")
    assert error["request_id"] == "trace-1"


def test_missing_organization_uses_error_body(client):
    error = _assert_error(client.get("/api/v1/orgs/nope"), 404, "not_found")
    assert error["message"] == "organization not found"


def test_conflict_uses_error_body(client, org):
    res = client.post("/api/v1/orgs", json={"name": "Again", "slug": "acme"})
    error = _assert_error(res, 409, "conflict")
    assert error["message"] == "slug already taken"


def test_validation_error_uses_error_body(client):
    res = client.post("/api/v1/orgs", json={})
    error = _assert_error(res, 422, "validation_error")
    assert error["message"] == "name: Field required"


def test_unexpected_exception_is_masked_as_500():
    app = create_app()

    @app.get("/api/v1/boom")
    def boom():
        raise RuntimeError("secret internals")

    with TestClient(app, raise_server_exceptions=False) as client:
        res = client.get("/api/v1/boom")
    error = _assert_error(res, 500, "internal_server_error")
    assert error["message"] == "internal server error"
    assert "secret" not in res.text
