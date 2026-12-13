from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app


def test_version_reports_version_and_git_sha(client):
    res = client.get("/api/v1/version")
    assert res.status_code == 200
    body = res.json()
    assert body["version"] == get_settings().app_version
    assert body["git_sha"] == get_settings().git_sha


def test_version_comes_from_settings(monkeypatch):
    monkeypatch.setenv("DOCUMIND_APP_VERSION", "9.8.7")
    monkeypatch.setenv("DOCUMIND_GIT_SHA", "abc1234")
    get_settings.cache_clear()
    try:
        app = create_app()
        with TestClient(app) as c:
            res = c.get("/api/v1/version")
        assert res.json() == {"version": "9.8.7", "git_sha": "abc1234"}
        assert app.version == "9.8.7"
    finally:
        get_settings.cache_clear()
