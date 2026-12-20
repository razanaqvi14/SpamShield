"""Initial schema: prediction_events and prediction_feedback.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-20
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "prediction_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("predicted_label", sa.String(length=10), nullable=False),
        sa.Column("spam_score", sa.Float(), nullable=True),
        sa.Column("decision_threshold", sa.Float(), nullable=True),
        sa.Column("confidence_tier", sa.String(length=16), nullable=True),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("model_version", sa.String(length=32), nullable=False),
        sa.Column("processing_time_ms", sa.Float(), nullable=False),
        sa.Column("message_length", sa.Integer(), nullable=False),
        sa.Column("was_truncated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.CheckConstraint("predicted_label IN ('ham', 'spam')", name="ck_prediction_label"),
        sa.CheckConstraint(
            "spam_score IS NULL OR (spam_score >= 0.0 AND spam_score <= 1.0)",
            name="ck_prediction_spam_score_range",
        ),
        sa.CheckConstraint(
            "decision_threshold IS NULL OR (decision_threshold > 0.0 AND decision_threshold < 1.0)",
            name="ck_prediction_threshold_range",
        ),
        sa.CheckConstraint("processing_time_ms >= 0.0", name="ck_prediction_processing_time"),
        sa.CheckConstraint("message_length >= 0", name="ck_prediction_message_length"),
    )
    op.create_index("ix_prediction_events_created_at", "prediction_events", ["created_at"])
    op.create_index(
        "ix_prediction_events_predicted_label", "prediction_events", ["predicted_label"]
    )
    op.create_index("ix_prediction_events_model_version", "prediction_events", ["model_version"])

    op.create_table(
        "prediction_feedback",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("prediction_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("corrected_label", sa.String(length=10), nullable=False),
        sa.Column("agrees_with_prediction", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["prediction_id"], ["prediction_events.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "corrected_label IN ('ham', 'spam')", name="ck_feedback_corrected_label"
        ),
    )
    op.create_index("ix_prediction_feedback_created_at", "prediction_feedback", ["created_at"])
    op.create_index(
        "ix_prediction_feedback_prediction_id",
        "prediction_feedback",
        ["prediction_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_prediction_feedback_prediction_id", table_name="prediction_feedback")
    op.drop_index("ix_prediction_feedback_created_at", table_name="prediction_feedback")
    op.drop_table("prediction_feedback")

    op.drop_index("ix_prediction_events_model_version", table_name="prediction_events")
    op.drop_index("ix_prediction_events_predicted_label", table_name="prediction_events")
    op.drop_index("ix_prediction_events_created_at", table_name="prediction_events")
    op.drop_table("prediction_events")
