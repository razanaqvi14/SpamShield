"""Root, liveness (/health), and readiness (/health/ready) endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from backend.app.api.schemas import HealthResponse
from backend.app.config import Settings
from backend.app.database.connection import DatabaseManager
from backend.app.dependencies import get_app_settings, get_db_manager, get_model_service
from backend.app.ml.adapter import ModelService

router = APIRouter(tags=["health"])


@router.get("/")
def root(
    model_service: ModelService = Depends(get_model_service),
    settings: Settings = Depends(get_app_settings),
) -> dict[str, object]:
    """Lightweight service banner with no database calls."""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "model_loaded": model_service.is_loaded,
        "docs_url": "/docs",
        "health_url": "/health",
        "readiness_url": "/health/ready",
        "endpoints": [
            "GET /health",
            "GET /health/ready",
            "GET /api/model-info",
            "POST /api/predict",
            "POST /api/feedback",
            "GET /api/stats",
        ],
    }


@router.get("/health", response_model=HealthResponse)
def liveness(
    response: Response,
    model_service: ModelService = Depends(get_model_service),
    db_manager: DatabaseManager = Depends(get_db_manager),
    settings: Settings = Depends(get_app_settings),
) -> HealthResponse:
    """Render liveness probe checking ML readiness only.

    Intentionally does NOT query Neon PostgreSQL so periodic health checks allow
    Neon Free computes to scale to zero and preserve the 100 CU-hours/month quota.
    """
    if not model_service.is_loaded:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return HealthResponse(
            status="unavailable",
            service=settings.app_name,
            version=settings.app_version,
            model={"loaded": False, "error": "Model artifacts unavailable"},
            database={"configured": db_manager.is_configured, "checked": False},
        )

    pred = model_service.predictor
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        model={
            "loaded": True,
            "model_name": pred.model_name,
            "model_version": pred.model_version,
        },
        database={"configured": db_manager.is_configured, "checked": False},
    )


@router.get("/health/ready", response_model=HealthResponse)
def readiness(
    response: Response,
    model_service: ModelService = Depends(get_model_service),
    db_manager: DatabaseManager = Depends(get_db_manager),
    settings: Settings = Depends(get_app_settings),
) -> HealthResponse:
    """Explicit readiness check verifying both ML model loading and live DB ping."""
    db_status = db_manager.ping()
    model_ok = model_service.is_loaded
    db_ok = bool(db_status["reachable"])

    model_payload: dict[str, object] = (
        {
            "loaded": True,
            "model_name": model_service.predictor.model_name,
            "model_version": model_service.predictor.model_version,
        }
        if model_ok
        else {"loaded": False, "error": "Model artifacts unavailable"}
    )

    if model_ok and db_ok:
        overall = "ok"
    elif model_ok and not db_ok:
        overall = "degraded"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        overall = "unavailable"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status=overall,
        service=settings.app_name,
        version=settings.app_version,
        model=model_payload,
        database={**db_status, "checked": True},
    )
