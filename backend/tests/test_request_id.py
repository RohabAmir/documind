def test_generates_request_id_when_absent(client):
    res = client.get("/api/v1/health")
    request_id = res.headers["x-request-id"]
    assert len(request_id) == 32
    assert request_id != client.get("/api/v1/health").headers["x-request-id"]


def test_reuses_incoming_request_id(client):
    res = client.get("/api/v1/health", headers={"X-Request-ID": "abc-123"})
    assert res.headers["x-request-id"] == "abc-123"


def test_replaces_invalid_incoming_request_id(client):
    res = client.get("/api/v1/health", headers={"X-Request-ID": "x" * 200})
    assert res.headers["x-request-id"] != "x" * 200
    assert len(res.headers["x-request-id"]) == 32


def test_request_id_header_on_error_responses(client):
    res = client.get("/api/v1/does-not-exist", headers={"X-Request-ID": "trace-1"})
    assert res.status_code == 404
    assert res.headers["x-request-id"] == "trace-1"
