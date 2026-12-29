"""Aggregate API router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import (
    appointments,
    assessments,
    auth,
    chat,
    directory,
    engine,
    health,
    history,
    ingestion,
    profile,
    recommendations,
    reports,
    resources,
    trackers,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(profile.router)
api_router.include_router(reports.router)
api_router.include_router(resources.router)
api_router.include_router(directory.router)
api_router.include_router(recommendations.router)
api_router.include_router(assessments.router)
api_router.include_router(chat.router)
api_router.include_router(trackers.router)
api_router.include_router(appointments.router)
api_router.include_router(history.router)
api_router.include_router(engine.router)
api_router.include_router(ingestion.router)
