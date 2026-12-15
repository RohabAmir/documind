import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_sqlite_database():
    with pytest.raises(ValidationError, match="must not point to SQLite in production"):
        Settings(environment="production", database_url="sqlite:///./documind.db")


def test_production_rejects_sqlite_regardless_of_case():
    with pytest.raises(ValidationError):
        Settings(environment=" Production ", database_url="SQLite:///./documind.db")


def test_production_accepts_postgres_database():
    settings = Settings(
        environment="production", database_url="postgresql+psycopg://user:pw@db/documind"
    )
    assert settings.environment == "production"


def test_development_allows_sqlite_database():
    settings = Settings(environment="development", database_url="sqlite:///./documind.db")
    assert settings.database_url == "sqlite:///./documind.db"
