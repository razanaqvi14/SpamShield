"""Privacy-first SQLAlchemy 2.x ORM models for prediction telemetry and feedback.

Raw SMS text, normalized text, URLs, emails, phone numbers, IP addresses, and
user identifiers are intentionally NOT stored.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.connection import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class PredictionEvent(Base):
    """Non-sensitive metadata recorded for a single spam classification event."""

    __tablename__ = "prediction_events"
    __table_args__ = (
        CheckConstraint("predicted_label IN ('ham', 'spam')", name="ck_prediction_label"),
        CheckConstraint(
            "spam_score IS NULL OR (spam_score >= 0.0 AND spam_score <= 1.0)",
            name="ck_prediction_spam_score_range",
        ),
        CheckConstraint(
            "decision_threshold IS NULL OR (decision_threshold > 0.0 AND decision_threshold < 1.0)",
            name="ck_prediction_threshold_range",
        ),
        CheckConstraint("processing_time_ms >= 0.0", name="ck_prediction_processing_time"),
        CheckConstraint("message_length >= 0", name="ck_prediction_message_length"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )
    predicted_label: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    spam_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    decision_threshold: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_tier: Mapped[str | None] = mapped_column(String(16), nullable=True)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    processing_time_ms: Mapped[float] = mapped_column(Float, nullable=False)
    message_length: Mapped[int] = mapped_column(Integer, nullable=False)
    was_truncated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    feedback: Mapped[PredictionFeedback | None] = relationship(
        back_populates="prediction",
        uselist=False,
        cascade="all, delete-orphan",
    )


class PredictionFeedback(Base):
    """Optional unverified user correction linked to a specific PredictionEvent."""

    __tablename__ = "prediction_feedback"
    __table_args__ = (
        CheckConstraint("corrected_label IN ('ham', 'spam')", name="ck_feedback_corrected_label"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    prediction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("prediction_events.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    corrected_label: Mapped[str] = mapped_column(String(10), nullable=False)
    agrees_with_prediction: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, index=True
    )

    prediction: Mapped[PredictionEvent] = relationship(back_populates="feedback")
