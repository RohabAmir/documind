from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import create_app


def test_ready_returns_200_when_database_is_reachable(client):
    res = client.get("/api/v1/ready")
    assert res.status_code == 200
    assert res.json() == {"status": "ready"}


class _UnreachableSession:
    def execute(self, *_args, **_kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def test_ready_returns_503_when_database_is_unreachable():
    app = create_app()
    app.dependency_overrides[get_db] = lambda: _UnreachableSession()
    with TestClient(app) as c:
        res = c.get("/api/v1/ready")
    assert res.status_code == 503
    body = res.json()["error"]
    assert body["code"] == "service_unavailable"
    assert body["message"] == "database not ready"
