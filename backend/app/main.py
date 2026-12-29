"""FastAPI application factory and entrypoint.

Run locally from the project root:

    .\\run-api.ps1

It sets ``PYTHONPATH`` to ``backend`` and the project root so the standalone
``recommendation_engine`` package is importable.
"""

from __future__ import annotations

import math
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging, get_logger

settings = get_settings()
logger = get_logger(__name__)
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

OPENAPI_TAGS = [
    {
        "name": "root",
        "description": "Service entrypoint and API discovery links.",
    },
    {
        "name": "health",
        "description": "Liveness and database reachability checks.",
    },
    {
        "name": "auth",
        "description": "Registration, login, tokens, and account security.",
    },
    {
        "name": "profile",
        "description": "Patient profile, preferences, and consent details.",
    },
    {
        "name": "documents",
        "description": (
            "Upload medical reports, list your documents, and generate "
            "report-aware insights."
        ),
    },
    {
        "name": "resources",
        "description": "Browse and search the healthcare resource catalog.",
    },
    {
        "name": "directory",
        "description": (
            "Synthetic demo doctors, hospitals/clinics, specialties, and "
            "booking options."
        ),
    },
    {
        "name": "recommendations",
        "description": "Relevance-ranked educational recommendations.",
    },
    {
        "name": "assessments",
        "description": "Symptom screening and urgency triage.",
    },
    {
        "name": "chat",
        "description": "Assistant conversations grounded in catalog resources.",
    },
    {
        "name": "trackers",
        "description": "Health measurements, entries, and summaries.",
    },
    {
        "name": "appointments",
        "description": "Manual or demo-directory appointment records.",
    },
    {
        "name": "history",
        "description": "Unified activity timeline for the current user.",
    },
    {
        "name": "engine",
        "description": "Raw embedding-ranking engine API and diagnostics.",
    },
    {
        "name": "ingestion",
        "description": "Superuser ingestion runs and demo-data seeding.",
    },
]


def _sanitise_non_finite(value: Any) -> Any:
    """Replace inf/nan so validation errors can be JSON-encoded."""
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, dict):
        return {key: _sanitise_non_finite(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitise_non_finite(item) for item in value]
    return value


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    if settings.auto_create_tables:
        from app.database.init_db import init_db

        init_db()
        logger.info("Database tables ensured (auto_create_tables=True)")
    if settings.seed_demo_on_startup and not settings.is_production:
        from app.database.session import SessionLocal
        from app.scrapers.seed_data import seed_demo_data

        db = SessionLocal()
        try:
            counts = seed_demo_data(db)
            logger.info("Demo directory seeded: %s", counts)
        except Exception:  # noqa: BLE001
            logger.exception("Demo directory seeding failed")
        finally:
            db.close()
    if settings.secret_key.startswith("dev-insecure") and settings.is_production:
        logger.warning("Insecure default SECRET_KEY used in production!")
    logger.info("%s v%s starting in %s mode", settings.app_name, settings.app_version, settings.environment)
    yield
    logger.info("Application shutdown complete")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Backend for an AI-powered healthcare recommendation platform. "
            "The recommendation engine itself is a separate reusable package."
        ),
        openapi_tags=OPENAPI_TAGS,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        detail = _sanitise_non_finite(jsonable_encoder(exc.errors()))
        return JSONResponse(status_code=422, content={"detail": detail})

    @app.get("/", tags=["root"])
    def root() -> dict[str, str]:
        return {
            "message": settings.app_name,
            "docs": "/docs",
            "api": settings.api_v1_prefix,
            "ui": "/ui/",
        }

    app.include_router(api_router, prefix=settings.api_v1_prefix)
    if FRONTEND_DIR.is_dir():
        app.mount("/ui", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="ui")
    return app


app = create_app()
