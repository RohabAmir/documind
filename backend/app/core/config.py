"""Application settings, loaded from environment variables (or a .env file)."""

from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="DOCUMIND_", extra="ignore")

    app_name: str = "DocuMind API"
    app_version: str = "0.1.0"
    git_sha: str = "unknown"
    environment: str = "development"
    database_url: str = "sqlite:///./documind.db"
    cors_origins: list[str] = ["http://localhost:3000"]
    max_upload_bytes: int = 5 * 1024 * 1024
    chunk_size: int = 1000
    chunk_overlap: int = 150
    log_level: LogLevel = "INFO"

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _production_must_not_use_sqlite(self) -> "Settings":
        is_production = self.environment.strip().lower() == "production"
        if is_production and self.database_url.lower().startswith("sqlite"):
            raise ValueError("DOCUMIND_DATABASE_URL must not point to SQLite in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
