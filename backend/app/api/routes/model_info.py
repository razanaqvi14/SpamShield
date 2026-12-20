"""Official offline Phase 2 model metadata endpoint."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.dependencies import get_model_service
from backend.app.ml.adapter import ModelService

router = APIRouter(prefix="/api", tags=["model"])


@router.get("/model-info")
def get_model_info(model_service: ModelService = Depends(get_model_service)) -> dict[str, Any]:
    """Return verified Phase 2 model metadata, CV leaderboard, and holdout metrics."""
    if not model_service.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML model metadata is currently unavailable.",
        )
    return model_service.model_info()
