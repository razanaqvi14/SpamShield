"""Database schema, constraint, repository, and Alembic migration tests (SQLite isolated)."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError

from backend.app.database.connection import Base, DatabaseManager
from backend.app.database.models import PredictionEvent, PredictionFeedback
from backend.app.database.repositories import (
    DuplicateFeedbackError,
    PredictionNotFoundError,
    create_feedback,
    create_prediction_event,
    get_aggregate_stats,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def db_manager() -> DatabaseManager:
    manager = DatabaseManager("sqlite:///:memory:")
    assert manager.engine is not None
    Base.metadata.create_all(manager.engine)
    yield manager
    manager.dispose()


def test_prediction_event_stores_no_raw_message_column() -> None:
    col_names = {col.name for col in PredictionEvent.__table__.columns}
    forbidden = {"message", "raw_message", "text", "ip_address", "email", "phone", "user_agent"}
    assert col_names.isdisjoint(forbidden)


def test_feedback_constraints_and_uniqueness(db_manager: DatabaseManager) -> None:
    session = db_manager.get_session()
    try:
        event = create_prediction_event(
            session,
            predicted_label="spam",
            spam_score=0.95,
            decision_threshold=0.42,
            confidence_tier="high",
            model_name="tfidf_word_char_linearsvc_cal",
            model_version="2.0.0",
            processing_time_ms=5.2,
            message_length=64,
            was_truncated=False,
        )
        fb = create_feedback(session, prediction_id=event.id, corrected_label="spam")
        assert fb.agrees_with_prediction is True

        with pytest.raises(DuplicateFeedbackError):
            create_feedback(session, prediction_id=event.id, corrected_label="ham")

        with pytest.raises(PredictionNotFoundError):
            create_feedback(session, prediction_id=uuid.uuid4(), corrected_label="ham")
    finally:
        session.close()


def test_invalid_label_check_constraint(db_manager: DatabaseManager) -> None:
    session = db_manager.get_session()
    try:
        bad = PredictionEvent(
            predicted_label="unknown",
            spam_score=0.5,
            model_name="m",
            model_version="2.0.0",
            processing_time_ms=1.0,
            message_length=10,
            was_truncated=False,
        )
        session.add(bad)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
    finally:
        session.close()


def test_invalid_score_check_constraint(db_manager: DatabaseManager) -> None:
    session = db_manager.get_session()
    try:
        bad = PredictionEvent(
            predicted_label="spam",
            spam_score=1.5,
            model_name="m",
            model_version="2.0.0",
            processing_time_ms=1.0,
            message_length=10,
            was_truncated=False,
        )
        session.add(bad)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
    finally:
        session.close()


def test_aggregate_stats_calculations(db_manager: DatabaseManager) -> None:
    session = db_manager.get_session()
    try:
        e1 = create_prediction_event(
            session,
            predicted_label="spam",
            spam_score=0.92,
            decision_threshold=0.42,
            confidence_tier="high",
            model_name="tfidf_word_char_linearsvc_cal",
            model_version="2.0.0",
            processing_time_ms=6.0,
            message_length=100,
            was_truncated=False,
        )
        e2 = create_prediction_event(
            session,
            predicted_label="ham",
            spam_score=0.05,
            decision_threshold=0.42,
            confidence_tier="high",
            model_name="tfidf_word_char_linearsvc_cal",
            model_version="2.0.0",
            processing_time_ms=4.0,
            message_length=40,
            was_truncated=False,
        )
        create_feedback(session, prediction_id=e1.id, corrected_label="spam")
        create_feedback(session, prediction_id=e2.id, corrected_label="spam")  # disagree

        stats = get_aggregate_stats(session)
        assert stats["total_predictions"] == 2
        assert stats["spam_predictions"] == 1
        assert stats["ham_predictions"] == 1
        assert stats["avg_processing_time_ms"] == 5.0
        assert stats["avg_message_length"] == 70.0
        assert stats["feedback"]["total_submitted"] == 2
        assert stats["feedback"]["agreed_count"] == 1
        assert stats["feedback"]["disagreed_count"] == 1
        assert stats["feedback"]["user_agreement_rate"] == 0.5
        assert "unverified" in stats["data_disclaimer"].lower()
    finally:
        session.close()


def test_alembic_upgrade_and_downgrade_on_sqlite(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_test.db"
    env = os.environ.copy()
    env["ALEMBIC_DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    env["PYTHONPATH"] = f"{REPO_ROOT}{os.pathsep}{REPO_ROOT / 'src'}"

    up = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert up.returncode == 0, f"Alembic upgrade failed: {up.stderr}"

    # The migrated schema must match the ORM models exactly (no drift).
    check = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "check"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert check.returncode == 0, f"Schema drift detected: {check.stdout}{check.stderr}"

    down = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "downgrade", "base"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert down.returncode == 0, f"Alembic downgrade failed: {down.stderr}"


def test_cascade_delete_removes_feedback(db_manager: DatabaseManager) -> None:
    session = db_manager.get_session()
    try:
        event = create_prediction_event(
            session,
            predicted_label="ham",
            spam_score=0.02,
            decision_threshold=0.42,
            confidence_tier="high",
            model_name="m",
            model_version="2.0.0",
            processing_time_ms=2.0,
            message_length=20,
            was_truncated=False,
        )
        create_feedback(session, prediction_id=event.id, corrected_label="ham")
        session.delete(event)
        session.commit()
        assert session.query(PredictionFeedback).count() == 0
    finally:
        session.close()


def test_alembic_cli_runs_outside_pytest_import_path(tmp_path) -> None:
    """Run the real `alembic` console script (not pytest's sys.path) from an unrelated folder,
    exactly as the deployment guide instructs, to catch import-path breakage in env.py."""
    import os
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    repo = Path(__file__).resolve().parents[2]
    exe = shutil.which("alembic", path=str(Path(sys.executable).parent))
    assert exe, "alembic console script not found next to the Python interpreter"
    env = {k: v for k, v in os.environ.items() if k not in {"DATABASE_URL", "PYTHONPATH"}}
    env["DATABASE_URL_UNPOOLED"] = f"sqlite:///{(tmp_path / 'cli.db').as_posix()}"
    result = subprocess.run(
        [exe, "-c", str(repo / "backend" / "alembic.ini"), "upgrade", "head"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    current = subprocess.run(
        [exe, "-c", str(repo / "backend" / "alembic.ini"), "current"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert "0001_initial_schema (head)" in current.stdout
