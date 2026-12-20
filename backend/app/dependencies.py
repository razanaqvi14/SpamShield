"""Shared FastAPI dependency helpers."""

from __future__ import annotations

from fastapi import Request

from backend.app.config import Settings
from backend.app.database.connection import DatabaseManager
from backend.app.database.stats_cache import StatsCache
from backend.app.ml.adapter import ModelService


def get_model_service(request: Request) -> ModelService:
    return request.app.state.model_service


def get_db_manager(request: Request) -> DatabaseManager:
    return request.app.state.db_manager


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_stats_cache(request: Request) -> StatsCache:
    return request.app.state.stats_cache
