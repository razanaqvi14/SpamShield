"""Pydantic v2 request and response schemas for the SpamShield API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from spamshield.config import MAX_INPUT_CHARS

LabelLiteral = Literal["ham", "spam"]


class SignalFlag(BaseModel):
    signal: str
    label: str


class TermAttribution(BaseModel):
    feature: str
    direction: LabelLiteral
    weight: float


class PredictRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=False)

    message: str = Field(
        ...,
        min_length=1,
        max_length=MAX_INPUT_CHARS * 4,
        description="SMS or text message to classify.",
    )

    @field_validator("message")
    @classmethod
    def must_not_be_whitespace_only(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message must not be empty or whitespace-only.")
        return value


class PredictResponse(BaseModel):
    prediction_id: uuid.UUID | None = Field(
        default=None,
        description="Unique event ID when persisted to PostgreSQL; null if logging failed.",
    )
    logged: bool = Field(
        description="Whether non-sensitive metadata was persisted to the database.",
    )
    label: LabelLiteral
    display_label: Literal["SPAM", "NOT SPAM"]
    is_spam: bool
    spam_probability: float | None = Field(
        default=None,
        description="Calibrated probability P(spam) in [0, 1] when supported by the model.",
    )
    ham_probability: float | None = Field(default=None)
    threshold: float
    confidence_tier: Literal["high", "medium", "low"]
    probability_calibrated: bool
    processing_time_ms: float
    message_length: int
    truncated: bool
    model_name: str
    model_version: str
    signals: list[SignalFlag] = Field(default_factory=list)
    top_terms: list[TermAttribution] = Field(default_factory=list)


class FeedbackRequest(BaseModel):
    prediction_id: uuid.UUID
    corrected_label: LabelLiteral


class FeedbackResponse(BaseModel):
    feedback_id: uuid.UUID
    prediction_id: uuid.UUID
    corrected_label: LabelLiteral
    agrees_with_prediction: bool
    created_at: datetime
    message: str


class FeedbackStats(BaseModel):
    total_submitted: int
    agreed_count: int
    disagreed_count: int
    user_agreement_rate: float | None


class ModelUsageEntry(BaseModel):
    model_version: str
    model_name: str
    prediction_count: int


class StatsResponse(BaseModel):
    total_predictions: int
    spam_predictions: int
    ham_predictions: int
    avg_processing_time_ms: float
    avg_message_length: float
    feedback: FeedbackStats
    models: list[ModelUsageEntry]
    data_disclaimer: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded", "unavailable"]
    service: str
    version: str
    model: dict[str, Any]
    database: dict[str, Any]


class ErrorResponse(BaseModel):
    detail: str
    error_code: str | None = None
