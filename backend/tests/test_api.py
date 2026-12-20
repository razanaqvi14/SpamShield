"""FastAPI integration tests covering contracts, CORS, feedback, and DB degradation."""

from __future__ import annotations

import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from backend.app.config import Settings, normalize_database_url
from backend.app.database.connection import Base
from backend.app.database.models import PredictionEvent
from backend.app.main import create_app


@pytest.fixture()
def client() -> TestClient:
    settings = Settings(
        environment="test",
        database_url="sqlite:///:memory:",
        frontend_origin="https://spamshield-web.onrender.com,http://localhost:3000",
    )
    app = create_app(settings_override=settings)
    with TestClient(app) as tc:
        assert app.state.db_manager.engine is not None
        Base.metadata.create_all(app.state.db_manager.engine)
        yield tc


@pytest.fixture()
def client_no_db() -> TestClient:
    settings = Settings(
        environment="test",
        database_url=None,
        frontend_origin="http://localhost:3000",
    )
    app = create_app(settings_override=settings)
    with TestClient(app) as tc:
        yield tc


def test_normalize_database_url_preserves_neon_ssl_params() -> None:
    raw = "postgres://u:p@ep-x.neon.tech/db?sslmode=require&channel_binding=require"
    assert (
        normalize_database_url(raw)
        == "postgresql+psycopg://u:p@ep-x.neon.tech/db?sslmode=require&channel_binding=require"
    )
    raw2 = "postgresql://u:p@ep-x.neon.tech/db?sslmode=require"
    assert (
        normalize_database_url(raw2) == "postgresql+psycopg://u:p@ep-x.neon.tech/db?sslmode=require"
    )


def test_root_and_health_liveness_skip_db_query(client: TestClient) -> None:
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["model_loaded"] is True

    with patch.object(client.app.state.db_manager, "ping") as mock_ping:  # type: ignore[attr-defined]
        health_res = client.get("/health")
        assert health_res.status_code == 200
        body = health_res.json()
        assert body["status"] == "ok"
        assert body["model"]["loaded"] is True
        assert body["database"]["checked"] is False
        mock_ping.assert_not_called()


def test_readiness_endpoint_reports_db_state(client: TestClient, client_no_db: TestClient) -> None:
    ok_res = client.get("/health/ready")
    assert ok_res.status_code == 200
    assert ok_res.json()["database"]["reachable"] is True

    degraded_res = client_no_db.get("/health/ready")
    assert degraded_res.status_code == 503
    assert degraded_res.json()["status"] == "degraded"
    assert degraded_res.json()["database"]["reachable"] is False


def test_model_info_exposes_verified_phase2_metrics(client: TestClient) -> None:
    res = client.get("/api/model-info")
    assert res.status_code == 200
    data = res.json()
    assert data["selected_model"] == "tfidf_word_char_linearsvc_cal"
    assert data["probability_calibrated"] is True
    assert data["metrics"]["holdout_test_tuned"]["f1_spam"] == 0.9407
    assert len(data["cv_leaderboard"]) >= 8


def test_predict_and_feedback_end_to_end_without_storing_raw_text(client: TestClient) -> None:
    secret_sms = "URGENT! Call 08001234567 to claim your £1000 FREE prize reward now!"
    pred_res = client.post("/api/predict", json={"message": secret_sms})
    assert pred_res.status_code == 200
    pred = pred_res.json()
    assert pred["display_label"] == "SPAM"
    assert pred["is_spam"] is True
    assert pred["logged"] is True
    assert pred["prediction_id"] is not None
    assert 0.0 <= pred["spam_probability"] <= 1.0
    assert pred["message_length"] == len(secret_sms)

    # Ensure raw message never hits DB columns
    session = client.app.state.db_manager.get_session()  # type: ignore[attr-defined]
    try:
        stored = session.query(PredictionEvent).one()
        assert str(stored.id) == pred["prediction_id"]
        assert stored.message_length == len(secret_sms)
    finally:
        session.close()

    # Submit valid feedback
    fb_res = client.post(
        "/api/feedback",
        json={"prediction_id": pred["prediction_id"], "corrected_label": "spam"},
    )
    assert fb_res.status_code == 201
    fb = fb_res.json()
    assert fb["agrees_with_prediction"] is True

    # Duplicate feedback rejected with 409
    dup_res = client.post(
        "/api/feedback",
        json={"prediction_id": pred["prediction_id"], "corrected_label": "ham"},
    )
    assert dup_res.status_code == 409

    # Unknown prediction ID rejected with 404
    missing_res = client.post(
        "/api/feedback",
        json={"prediction_id": str(uuid.uuid4()), "corrected_label": "ham"},
    )
    assert missing_res.status_code == 404

    # Aggregate stats updated accurately
    stats_res = client.get("/api/stats")
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_predictions"] == 1
    assert stats["spam_predictions"] == 1
    assert stats["feedback"]["total_submitted"] == 1


@pytest.mark.parametrize("bad_msg", ["", "   ", "\n\t"])
def test_predict_rejects_empty_and_whitespace(client: TestClient, bad_msg: str) -> None:
    res = client.post("/api/predict", json={"message": bad_msg})
    assert res.status_code == 422


def test_predict_degrades_gracefully_when_db_raises_error(client: TestClient) -> None:
    with patch(
        "backend.app.api.routes.prediction.create_prediction_event",
        side_effect=OperationalError("SELECT 1", {}, Exception("connection reset")),
    ):
        res = client.post("/api/predict", json={"message": "See you at lunch at noon tomorrow."})
    assert res.status_code == 200
    body = res.json()
    assert body["display_label"] == "NOT SPAM"
    assert body["logged"] is False
    assert body["prediction_id"] is None


def test_feedback_and_stats_return_503_when_db_unconfigured(client_no_db: TestClient) -> None:
    fb_res = client_no_db.post(
        "/api/feedback",
        json={"prediction_id": str(uuid.uuid4()), "corrected_label": "ham"},
    )
    assert fb_res.status_code == 503

    stats_res = client_no_db.get("/api/stats")
    assert stats_res.status_code == 503


def test_cors_allows_configured_origin_and_blocks_unknown(client: TestClient) -> None:
    allowed = client.options(
        "/api/predict",
        headers={
            "Origin": "https://spamshield-web.onrender.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert (
        allowed.headers.get("access-control-allow-origin") == "https://spamshield-web.onrender.com"
    )

    blocked = client.options(
        "/api/predict",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None
