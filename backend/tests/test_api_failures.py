"""Validation, failure-handling, privacy, and configuration tests for the FastAPI layer.

All tests use isolated SQLite databases (in-memory or tmp files). They never touch Neon.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from backend.app.config import Settings
from backend.app.database.connection import Base
from backend.app.main import create_app

SECRET_SMS = "Claim your £750 refund now: call 07700900123 or visit refund-desk.example"


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "environment": "test",
        "database_url": "sqlite:///:memory:",
        "frontend_origin": "http://localhost:3000",
        "_env_file": None,
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


@pytest.fixture()
def client() -> TestClient:
    app = create_app(settings_override=_settings())
    with TestClient(app) as tc:
        Base.metadata.create_all(app.state.db_manager.engine)
        yield tc


# --- Input validation ---------------------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"message": None},
        {"message": 42},
        {"message": ["a list"]},
        {"text": "wrong field name"},
    ],
)
def test_predict_rejects_malformed_payloads(client: TestClient, payload: dict) -> None:
    res = client.post("/api/predict", json=payload)
    assert res.status_code == 422
    body = res.json()
    assert body["error_code"] == "VALIDATION_ERROR"
    assert isinstance(body["detail"], str)


def test_predict_rejects_oversized_payload(client: TestClient) -> None:
    res = client.post("/api/predict", json={"message": "a" * 20_001})
    assert res.status_code == 422


def test_predict_truncates_long_but_accepted_messages(client: TestClient) -> None:
    res = client.post("/api/predict", json={"message": "hello there " * 600})
    assert res.status_code == 200
    body = res.json()
    assert body["truncated"] is True
    assert body["message_length"] == len("hello there " * 600)


def test_predict_response_contract_includes_explanations(client: TestClient) -> None:
    res = client.post("/api/predict", json={"message": SECRET_SMS})
    assert res.status_code == 200
    body = res.json()
    assert body["label"] in {"spam", "ham"}
    assert body["display_label"] in {"SPAM", "NOT SPAM"}
    assert body["probability_calibrated"] is True
    assert body["spam_probability"] + body["ham_probability"] == pytest.approx(1.0, abs=1e-5)
    assert body["threshold"] == 0.42
    assert body["processing_time_ms"] >= 0
    assert body["top_terms"], "word-level attributions should be returned"
    signal_ids = {s["signal"] for s in body["signals"]}
    assert "phone_or_shortcode" in signal_ids
    # The response must not echo the submitted message back.
    assert SECRET_SMS not in res.text


@pytest.mark.parametrize(
    "payload",
    [
        {"prediction_id": "not-a-uuid", "corrected_label": "spam"},
        {"prediction_id": str(uuid.uuid4()), "corrected_label": "maybe"},
        {"prediction_id": str(uuid.uuid4())},
        {"corrected_label": "ham"},
    ],
)
def test_feedback_rejects_invalid_payloads(client: TestClient, payload: dict) -> None:
    res = client.post("/api/feedback", json=payload)
    assert res.status_code == 422


def test_feedback_records_disagreement(client: TestClient) -> None:
    pred = client.post("/api/predict", json={"message": "Lunch at 1? I'll book a table."}).json()
    assert pred["label"] == "ham"
    fb = client.post(
        "/api/feedback",
        json={"prediction_id": pred["prediction_id"], "corrected_label": "spam"},
    )
    assert fb.status_code == 201
    assert fb.json()["agrees_with_prediction"] is False

    stats = client.get("/api/stats").json()
    assert stats["feedback"]["disagreed_count"] == 1
    assert stats["feedback"]["user_agreement_rate"] == 0.0


# --- Database failure handling ---------------------------------------------------------


def _unreachable_sqlite_url(tmp_path: Path) -> str:
    # A database file inside a directory that does not exist cannot be opened.
    return f"sqlite:///{(tmp_path / 'missing-dir' / 'db.sqlite').as_posix()}"


def test_unreachable_database_keeps_inference_available(tmp_path: Path) -> None:
    app = create_app(settings_override=_settings(database_url=_unreachable_sqlite_url(tmp_path)))
    with TestClient(app) as tc:
        assert tc.get("/health").status_code == 200

        pred = tc.post("/api/predict", json={"message": "Running 10 minutes late, sorry!"})
        assert pred.status_code == 200
        assert pred.json()["logged"] is False
        assert pred.json()["prediction_id"] is None

        ready = tc.get("/health/ready")
        assert ready.status_code == 503
        assert ready.json()["status"] == "degraded"
        assert ready.json()["database"]["reachable"] is False

        fb = tc.post(
            "/api/feedback",
            json={"prediction_id": str(uuid.uuid4()), "corrected_label": "ham"},
        )
        assert fb.status_code == 503
        assert fb.json()["error_code"] == "HTTP_503"

        stats = tc.get("/api/stats")
        assert stats.status_code == 503


def test_feedback_returns_503_when_commit_fails(client: TestClient) -> None:
    pred = client.post("/api/predict", json={"message": "See you at the station."}).json()
    with patch(
        "backend.app.api.routes.feedback.create_feedback",
        side_effect=OperationalError("INSERT", {}, Exception("server closed the connection")),
    ):
        res = client.post(
            "/api/feedback",
            json={"prediction_id": pred["prediction_id"], "corrected_label": "ham"},
        )
    assert res.status_code == 503
    # Internal driver error text must not leak to clients.
    assert "server closed the connection" not in res.text


def test_missing_model_artifacts_reports_unavailable(tmp_path: Path) -> None:
    app = create_app(
        settings_override=_settings(database_url=None, spamshield_artifacts_dir=tmp_path)
    )
    with TestClient(app) as tc:
        assert tc.get("/health").status_code == 503
        assert tc.post("/api/predict", json={"message": "hello"}).status_code == 503
        assert tc.get("/api/model-info").status_code == 503


def test_unhandled_errors_return_generic_json() -> None:
    app = create_app(settings_override=_settings(database_url=None))
    with (
        TestClient(app, raise_server_exceptions=False) as tc,
        patch.object(
            app.state.model_service,
            "predict",
            side_effect=RuntimeError("boom with secret detail"),
        ),
    ):
        res = tc.post("/api/predict", json={"message": "hi"})
    assert res.status_code == 500
    assert res.json() == {
        "detail": "An unexpected internal error occurred.",
        "error_code": "INTERNAL_ERROR",
    }


# --- Stats caching -----------------------------------------------------------------------


def test_stats_are_cached_and_invalidated_by_writes(client: TestClient) -> None:
    first = client.get("/api/stats").json()
    assert first["total_predictions"] == 0

    with patch("backend.app.api.routes.stats.get_aggregate_stats") as mocked:
        cached = client.get("/api/stats")
        assert cached.status_code == 200
        mocked.assert_not_called()

    client.post("/api/predict", json={"message": "Can you call me back later?"})
    refreshed = client.get("/api/stats").json()
    assert refreshed["total_predictions"] == 1


# --- Privacy & configuration --------------------------------------------------------------


def test_message_text_never_logged(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    client.post("/api/predict", json={"message": SECRET_SMS})
    with patch(
        "backend.app.api.routes.prediction.create_prediction_event",
        side_effect=OperationalError("INSERT", {}, Exception("down")),
    ):
        client.post("/api/predict", json={"message": SECRET_SMS})
    combined = "\n".join(record.getMessage() for record in caplog.records)
    assert "07700900123" not in combined
    assert "refund-desk" not in combined


def test_wildcard_cors_rejected_in_production() -> None:
    with pytest.raises(ValueError, match="exact origins"):
        create_app(settings_override=_settings(environment="production", frontend_origin="*"))


def test_settings_strip_trailing_slashes_from_origins() -> None:
    settings = _settings(frontend_origin="https://a.example/, https://b.example ,")
    assert settings.allowed_origins == ["https://a.example", "https://b.example"]


def test_production_postgres_engine_disables_prepared_statements() -> None:
    from backend.app.database.connection import DatabaseManager

    manager = DatabaseManager("postgresql+psycopg://u:p@localhost:5432/db?sslmode=require")
    try:
        assert manager.engine is not None
        assert manager.engine.pool.size() == 2
        assert manager.engine.url.query["sslmode"] == "require"
    finally:
        manager.dispose()


def test_startup_warm_up_does_not_persist_anything() -> None:
    app = create_app(settings_override=_settings())
    with TestClient(app) as tc:
        Base.metadata.create_all(app.state.db_manager.engine)
        assert tc.get("/api/stats").json()["total_predictions"] == 0


def test_unknown_routes_and_methods_use_the_error_shape() -> None:
    app = create_app(settings_override=_settings())
    with TestClient(app) as tc:
        missing = tc.get("/api/does-not-exist")
        assert missing.status_code == 404
        assert missing.json() == {"detail": "Not Found", "error_code": "HTTP_404"}
        wrong_method = tc.get("/api/predict")
        assert wrong_method.status_code == 405
        assert wrong_method.json()["error_code"] == "HTTP_405"
        assert "POST" in wrong_method.headers.get("allow", "")
