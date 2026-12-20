"""Environment-driven backend configuration with safe Neon PostgreSQL URL handling."""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ARTIFACTS_DIR = REPO_ROOT / "artifacts"
DEFAULT_EVALUATION_DIR = REPO_ROOT / "docs" / "evaluation"


def normalize_database_url(raw_url: str | None) -> str | None:
    """Normalize PostgreSQL URL schemes to SQLAlchemy 2.x psycopg3 format.

    Preserves query parameters such as ``sslmode=require`` and
    ``channel_binding=require`` required by Neon PostgreSQL.
    """
    if not raw_url:
        return None
    url = raw_url.strip()
    if not url:
        return None
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / "backend" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "SpamShield API"
    app_version: str = "2.0.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Database (Neon PostgreSQL)
    database_url: str | None = Field(default=None)
    database_url_unpooled: str | None = Field(default=None)
    db_pool_size: int = 2
    db_max_overflow: int = 3
    db_pool_recycle_seconds: int = 240
    db_connect_timeout_seconds: int = 5

    # CORS — comma-separated exact origins (never '*' in production)
    frontend_origin: str = "http://localhost:3000,http://127.0.0.1:3000"

    # ML artifact paths (defaults to Phase 2 artifacts/ directory)
    spamshield_artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR
    spamshield_evaluation_dir: Path = DEFAULT_EVALUATION_DIR
    verify_artifact_checksum: bool = True

    # Aggregate /api/stats responses are cached briefly so page views do not keep the
    # Neon compute awake (Neon Free bills compute hours while the database is active).
    stats_cache_ttl_seconds: float = 30.0

    @property
    def normalized_database_url(self) -> str | None:
        return normalize_database_url(self.database_url)

    @property
    def normalized_migration_url(self) -> str | None:
        return normalize_database_url(self.database_url_unpooled or self.database_url)

    @property
    def allowed_origins(self) -> list[str]:
        origins = [item.strip().rstrip("/") for item in self.frontend_origin.split(",")]
        return [origin for origin in origins if origin]

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    def validate_for_runtime(self) -> None:
        """Fail fast on configuration that would be unsafe in production."""
        if self.is_production and "*" in self.allowed_origins:
            raise ValueError("FRONTEND_ORIGIN must list exact origins in production, not '*'.")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


def configure_logging(level: str = "INFO") -> None:
    """Configure structured, PII-free application logging."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
