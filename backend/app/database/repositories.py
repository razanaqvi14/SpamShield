"""Repository functions encapsulating SQLAlchemy queries and aggregate telemetry."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database.models import PredictionEvent, PredictionFeedback


class PredictionNotFoundError(LookupError):
    """Raised when feedback references an unknown prediction ID."""


class DuplicateFeedbackError(RuntimeError):
    """Raised when feedback has already been submitted for a prediction ID."""


def create_prediction_event(
    session: Session,
    *,
    predicted_label: str,
    spam_score: float | None,
    decision_threshold: float | None,
    confidence_tier: str | None,
    model_name: str,
    model_version: str,
    processing_time_ms: float,
    message_length: int,
    was_truncated: bool,
) -> PredictionEvent:
    """Persist non-sensitive metadata for a prediction and return the ORM row."""
    event = PredictionEvent(
        predicted_label=predicted_label,
        spam_score=spam_score,
        decision_threshold=decision_threshold,
        confidence_tier=confidence_tier,
        model_name=model_name,
        model_version=model_version,
        processing_time_ms=processing_time_ms,
        message_length=message_length,
        was_truncated=was_truncated,
    )
    session.add(event)
    session.commit()
    session.refresh(event)
    return event


def create_feedback(
    session: Session,
    *,
    prediction_id: uuid.UUID,
    corrected_label: str,
) -> PredictionFeedback:
    """Persist a single user-submitted feedback entry linked to an existing prediction."""
    prediction = session.get(PredictionEvent, prediction_id)
    if prediction is None:
        raise PredictionNotFoundError(f"Prediction {prediction_id} not found.")

    existing = session.execute(
        select(PredictionFeedback).where(PredictionFeedback.prediction_id == prediction_id)
    ).scalar_one_or_none()
    if existing is not None:
        raise DuplicateFeedbackError(
            f"Feedback has already been submitted for prediction {prediction_id}."
        )

    feedback = PredictionFeedback(
        prediction_id=prediction_id,
        corrected_label=corrected_label,
        agrees_with_prediction=(corrected_label == prediction.predicted_label),
    )
    session.add(feedback)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise DuplicateFeedbackError(
            f"Feedback has already been submitted for prediction {prediction_id}."
        ) from exc
    session.refresh(feedback)
    return feedback


def get_aggregate_stats(session: Session) -> dict[str, Any]:
    """Compute privacy-safe aggregate production telemetry counts."""
    pred_row = session.execute(
        select(
            func.count(PredictionEvent.id),
            func.sum(case((PredictionEvent.predicted_label == "spam", 1), else_=0)),
            func.sum(case((PredictionEvent.predicted_label == "ham", 1), else_=0)),
            func.avg(PredictionEvent.processing_time_ms),
            func.avg(PredictionEvent.message_length),
        )
    ).one()

    total_predictions = int(pred_row[0] or 0)
    spam_predictions = int(pred_row[1] or 0)
    ham_predictions = int(pred_row[2] or 0)
    avg_latency_ms = round(float(pred_row[3]), 2) if pred_row[3] is not None else 0.0
    avg_message_length = round(float(pred_row[4]), 1) if pred_row[4] is not None else 0.0

    fb_row = session.execute(
        select(
            func.count(PredictionFeedback.id),
            func.sum(case((PredictionFeedback.agrees_with_prediction.is_(True), 1), else_=0)),
            func.sum(case((PredictionFeedback.agrees_with_prediction.is_(False), 1), else_=0)),
        )
    ).one()

    total_feedback = int(fb_row[0] or 0)
    agreed_count = int(fb_row[1] or 0)
    disagreed_count = int(fb_row[2] or 0)
    agreement_rate = round(agreed_count / total_feedback, 4) if total_feedback > 0 else None

    version_rows = session.execute(
        select(
            PredictionEvent.model_version,
            PredictionEvent.model_name,
            func.count(PredictionEvent.id),
        )
        .group_by(PredictionEvent.model_version, PredictionEvent.model_name)
        .order_by(func.count(PredictionEvent.id).desc())
    ).all()

    return {
        "total_predictions": total_predictions,
        "spam_predictions": spam_predictions,
        "ham_predictions": ham_predictions,
        "avg_processing_time_ms": avg_latency_ms,
        "avg_message_length": avg_message_length,
        "feedback": {
            "total_submitted": total_feedback,
            "agreed_count": agreed_count,
            "disagreed_count": disagreed_count,
            "user_agreement_rate": agreement_rate,
        },
        "models": [
            {"model_version": v, "model_name": n, "prediction_count": int(c)}
            for v, n, c in version_rows
        ],
        "data_disclaimer": (
            "Production usage and user feedback telemetry are unverified live signals "
            "and must not be interpreted as official test-set accuracy or ground truth."
        ),
    }
