"""Aggregate non-PII production telemetry statistics endpoint."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from backend.app.api.schemas import StatsResponse
from backend.app.database.connection import DatabaseManager
from backend.app.database.repositories import get_aggregate_stats
from backend.app.database.stats_cache import StatsCache
from backend.app.dependencies import get_db_manager, get_stats_cache

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["stats"])


@router.get("/stats", response_model=StatsResponse)
def fetch_stats(
    db_manager: DatabaseManager = Depends(get_db_manager),
    cache: StatsCache = Depends(get_stats_cache),
) -> StatsResponse:
    """Return aggregate prediction counts and unverified user feedback metrics."""
    if not db_manager.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Statistics are currently unavailable (database not configured).",
        )

    cached = cache.get()
    if cached is not None:
        return StatsResponse(**cached)

    session = db_manager.get_session()
    try:
        data = get_aggregate_stats(session)
        cache.set(data)
        return StatsResponse(**data)
    except SQLAlchemyError as exc:
        logger.warning("Stats query failed (%s).", exc.__class__.__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Statistics could not be loaded because the database is temporarily unavailable.",
        ) from exc
    finally:
        session.close()
