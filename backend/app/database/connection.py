"""SQLAlchemy 2.x engine management and Neon PostgreSQL connectivity checks."""

from __future__ import annotations

import logging
import time
from typing import Any

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    """Base declarative class for SpamShield ORM models."""


class DatabaseManager:
    """Manages a small, serverless-friendly SQLAlchemy 2.x engine and sessions."""

    def __init__(
        self,
        database_url: str | None,
        *,
        pool_size: int = 2,
        max_overflow: int = 3,
        pool_recycle_seconds: int = 240,
        connect_timeout_seconds: int = 5,
    ) -> None:
        self.database_url = database_url
        self.pool_size = pool_size
        self.max_overflow = max_overflow
        self.pool_recycle_seconds = pool_recycle_seconds
        self.connect_timeout_seconds = connect_timeout_seconds
        self.engine: Engine | None = None
        self._session_factory: sessionmaker[Session] | None = None

        if database_url:
            self.engine = self._build_engine(database_url)
            self._session_factory = sessionmaker(
                bind=self.engine,
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
            )

    def _build_engine(self, url: str) -> Engine:
        if url.startswith("sqlite"):
            kwargs: dict[str, Any] = {
                "connect_args": {"check_same_thread": False},
                "future": True,
            }
            if ":memory:" in url:
                kwargs["poolclass"] = StaticPool
            return create_engine(url, **kwargs)

        return create_engine(
            url,
            pool_size=self.pool_size,
            max_overflow=self.max_overflow,
            pool_pre_ping=True,
            pool_recycle=self.pool_recycle_seconds,
            connect_args={
                "connect_timeout": self.connect_timeout_seconds,
                # Neon's pooled endpoint runs PgBouncer in transaction mode; disable psycopg's
                # automatic server-side prepared statements so pooled connections stay safe.
                "prepare_threshold": None,
            },
            future=True,
        )

    @property
    def is_configured(self) -> bool:
        return self.engine is not None and self._session_factory is not None

    def get_session(self) -> Session:
        if self._session_factory is None:
            raise RuntimeError("Database is not configured (DATABASE_URL missing).")
        return self._session_factory()

    def ping(self) -> dict[str, Any]:
        """Execute a lightweight SELECT 1 check (used only by /health/ready)."""
        if self.engine is None:
            return {
                "configured": False,
                "reachable": False,
                "latency_ms": None,
                "error": "unconfigured",
            }
        t0 = time.perf_counter()
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {"configured": True, "reachable": True, "latency_ms": latency_ms, "error": None}
        except SQLAlchemyError as exc:
            logger.warning("Database readiness ping failed: %s", exc.__class__.__name__)
            return {
                "configured": True,
                "reachable": False,
                "latency_ms": None,
                "error": exc.__class__.__name__,
            }

    def dispose(self) -> None:
        if self.engine is not None:
            self.engine.dispose()
