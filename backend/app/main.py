"""FastAPI application factory, lifespan model preload, CORS, and error handlers."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.api.routes import feedback, health, model_info, prediction, stats
from backend.app.config import Settings, configure_logging, get_settings
from backend.app.database.connection import DatabaseManager
from backend.app.database.stats_cache import StatsCache
from backend.app.ml.adapter import ModelService

logger = logging.getLogger(__name__)


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Create and configure the SpamShield FastAPI application."""
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)
    settings.validate_for_runtime()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        model_service = ModelService(
            artifacts_dir=settings.spamshield_artifacts_dir,
            evaluation_dir=settings.spamshield_evaluation_dir,
            verify_checksum=settings.verify_artifact_checksum,
        )
        model_service.load()

        db_manager = DatabaseManager(
            settings.normalized_database_url,
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_recycle_seconds=settings.db_pool_recycle_seconds,
            connect_timeout_seconds=settings.db_connect_timeout_seconds,
        )
        app_instance.state.settings = settings
        app_instance.state.model_service = model_service
        app_instance.state.db_manager = db_manager
        app_instance.state.stats_cache = StatsCache(settings.stats_cache_ttl_seconds)

        logger.info(
            "SpamShield API started (env=%s, model_loaded=%s, db_configured=%s, cors_origins=%s)",
            settings.environment,
            model_service.is_loaded,
            db_manager.is_configured,
            settings.allowed_origins,
        )
        yield
        db_manager.dispose()
        logger.info("SpamShield API shut down cleanly.")

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Privacy-first SMS spam classification API backed by a calibrated "
            "word + character TF-IDF LinearSVC pipeline and Neon PostgreSQL telemetry."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Return clean first error message without echoing sensitive input payloads
        errors = exc.errors()
        first_msg = errors[0].get("msg", "Invalid request payload.") if errors else "Invalid input."
        clean_msg = first_msg.removeprefix("Value error, ")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": clean_msg, "error_code": "VALIDATION_ERROR"},
        )

    # Registered on Starlette's base class so router-level 404/405 responses get the same shape.
    @application.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": str(exc.detail), "error_code": f"HTTP_{exc.status_code}"},
            headers=getattr(exc, "headers", None),
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled server error (%s) on %s", exc.__class__.__name__, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "An unexpected internal error occurred.",
                "error_code": "INTERNAL_ERROR",
            },
        )

    application.include_router(health.router)
    application.include_router(prediction.router)
    application.include_router(model_info.router)
    application.include_router(feedback.router)
    application.include_router(stats.router)

    return application


app = create_app()
