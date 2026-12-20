"""User feedback submission endpoint linked to PredictionEvent UUIDs."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from backend.app.api.schemas import FeedbackRequest, FeedbackResponse
from backend.app.database.connection import DatabaseManager
from backend.app.database.repositories import (
    DuplicateFeedbackError,
    PredictionNotFoundError,
    create_feedback,
)
from backend.app.database.stats_cache import StatsCache
from backend.app.dependencies import get_db_manager, get_stats_cache

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["feedback"])


@router.post("/feedback", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackRequest,
    db_manager: DatabaseManager = Depends(get_db_manager),
    stats_cache: StatsCache = Depends(get_stats_cache),
) -> FeedbackResponse:
    """Persist optional user-submitted correction for an existing prediction."""
    if not db_manager.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Feedback storage is currently unavailable (database not configured).",
        )

    session = db_manager.get_session()
    try:
        fb = create_feedback(
            session,
            prediction_id=payload.prediction_id,
            corrected_label=payload.corrected_label,
        )
        stats_cache.invalidate()
        return FeedbackResponse(
            feedback_id=fb.id,
            prediction_id=fb.prediction_id,
            corrected_label="spam" if fb.corrected_label == "spam" else "ham",
            agrees_with_prediction=fb.agrees_with_prediction,
            created_at=fb.created_at,
            message=("Thank you. Feedback recorded as an unverified production signal."),
        )
    except PredictionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referenced prediction ID was not found.",
        ) from exc
    except DuplicateFeedbackError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Feedback has already been submitted for this prediction.",
        ) from exc
    except SQLAlchemyError as exc:
        session.rollback()
        logger.warning("Feedback persistence failed (%s).", exc.__class__.__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Feedback could not be saved because the database is temporarily unavailable.",
        ) from exc
    finally:
        session.close()
