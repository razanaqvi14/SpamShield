"""Optional PostgreSQL integration test (e.g. against a disposable Neon branch).

Skipped unless ``SPAMSHIELD_TEST_DATABASE_URL`` is set. Point it at an EMPTY, disposable
database or Neon branch: the test runs ``alembic upgrade head``, exercises the API, and then
runs ``alembic downgrade base``, which DROPS the SpamShield tables.

As a safety guard the test refuses to run when the test URL equals ``DATABASE_URL`` or
``DATABASE_URL_UNPOOLED`` from the environment.
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings, normalize_database_url
from backend.app.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[2]
TEST_URL = os.environ.get("SPAMSHIELD_TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not TEST_URL, reason="SPAMSHIELD_TEST_DATABASE_URL not set (optional Postgres test)"
)


def _alembic(*args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["ALEMBIC_DATABASE_URL"] = TEST_URL or ""
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_postgres_migrations_and_api_roundtrip() -> None:
    assert TEST_URL is not None
    for live_var in ("DATABASE_URL", "DATABASE_URL_UNPOOLED"):
        live = os.environ.get(live_var)
        if live and normalize_database_url(live) == normalize_database_url(TEST_URL):
            pytest.fail(f"Refusing to run destructive test against {live_var}.")

    up = _alembic("upgrade", "head")
    assert up.returncode == 0, up.stderr
    try:
        settings = Settings(
            environment="test",
            database_url=TEST_URL,
            frontend_origin="http://localhost:3000",
            _env_file=None,  # type: ignore[call-arg]
        )
        app = create_app(settings_override=settings)
        with TestClient(app) as tc:
            assert tc.get("/health/ready").json()["database"]["reachable"] is True
            pred = tc.post("/api/predict", json={"message": "Meet you at the gym at 6"}).json()
            assert pred["logged"] is True
            fb = tc.post(
                "/api/feedback",
                json={"prediction_id": pred["prediction_id"], "corrected_label": "ham"},
            )
            assert fb.status_code == 201
            dup = tc.post(
                "/api/feedback",
                json={"prediction_id": pred["prediction_id"], "corrected_label": "spam"},
            )
            assert dup.status_code == 409
            missing = tc.post(
                "/api/feedback",
                json={"prediction_id": str(uuid.uuid4()), "corrected_label": "ham"},
            )
            assert missing.status_code == 404
            assert tc.get("/api/stats").json()["total_predictions"] >= 1
    finally:
        down = _alembic("downgrade", "base")
        assert down.returncode == 0, down.stderr
