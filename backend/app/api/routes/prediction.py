"""Prediction endpoint with graceful database failure degradation."""

from __future__ import annotations

import logging
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from backend.app.api.schemas import PredictRequest, PredictResponse, SignalFlag, TermAttribution
from backend.app.database.connection import DatabaseManager
from backend.app.database.repositories import create_prediction_event
from backend.app.database.stats_cache import StatsCache
from backend.app.dependencies import get_db_manager, get_model_service, get_stats_cache
from backend.app.ml.adapter import ModelService
from spamshield.inference import InvalidInputError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["prediction"])


@router.post("/predict", response_model=PredictResponse)
def predict_message(
    payload: PredictRequest,
    model_service: ModelService = Depends(get_model_service),
    db_manager: DatabaseManager = Depends(get_db_manager),
    stats_cache: StatsCache = Depends(get_stats_cache),
) -> PredictResponse:
    """Classify an SMS/text message and persist non-sensitive telemetry metadata.

    Raw message content is NEVER logged or stored in PostgreSQL.
    If the database is unconfigured or temporarily unavailable, inference still
    returns HTTP 200 with ``prediction_id: null`` and ``logged: false``.
    """
    if not model_service.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML model is currently unavailable.",
        )

    t0 = time.perf_counter()
    try:
        result = model_service.predict(payload.message)
    except InvalidInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    processing_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    spam_score = result.spam_probability if result.probability_calibrated else None
    ham_score = result.ham_probability if result.probability_calibrated else None

    prediction_id: uuid.UUID | None = None
    logged = False

    if db_manager.is_configured:
        session = db_manager.get_session()
        try:
            event = create_prediction_event(
                session,
                predicted_label=result.label,
                spam_score=spam_score,
                decision_threshold=result.threshold,
                confidence_tier=result.confidence_tier,
                model_name=result.model_name,
                model_version=result.model_version,
                processing_time_ms=processing_ms,
                message_length=result.original_char_count,
                was_truncated=result.truncated,
            )
            prediction_id = event.id
            logged = True
            stats_cache.invalidate()
        except SQLAlchemyError as exc:
            session.rollback()
            logger.warning(
                "Prediction metadata logging skipped due to DB error (%s); returning prediction.",
                exc.__class__.__name__,
            )
        finally:
            session.close()

    return PredictResponse(
        prediction_id=prediction_id,
        logged=logged,
        label="spam" if result.is_spam else "ham",
        display_label="SPAM" if result.is_spam else "NOT SPAM",
        is_spam=result.is_spam,
        spam_probability=spam_score,
        ham_probability=ham_score,
        threshold=result.threshold,
        confidence_tier=result.confidence_tier,  # type: ignore[arg-type]
        probability_calibrated=result.probability_calibrated,
        processing_time_ms=processing_ms,
        message_length=result.original_char_count,
        truncated=result.truncated,
        model_name=result.model_name,
        model_version=result.model_version,
        signals=[SignalFlag(**sig) for sig in result.signals],
        top_terms=[TermAttribution(**term) for term in result.top_terms],
    )
