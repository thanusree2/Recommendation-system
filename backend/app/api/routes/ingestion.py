"""Resource ingestion endpoints (admin-only execution)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import DbSession, SuperUser
from app.core.exceptions import NotFoundError
from app.schemas.ingestion import (
    DemoSeedResponse,
    IngestionReport,
    IngestionRequest,
    IngestionSourcesResponse,
)
from app.scrapers.registry import available_sources, get_scraper
from app.scrapers.seed_data import seed_demo_data
from app.services.ingestion_service import IngestionService

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


@router.get("/sources", response_model=IngestionSourcesResponse)
def list_sources() -> IngestionSourcesResponse:
    return IngestionSourcesResponse(sources=available_sources())


@router.post("/seed-demo", response_model=DemoSeedResponse)
def seed_demo(superuser: SuperUser, db: DbSession) -> DemoSeedResponse:
    return DemoSeedResponse(**seed_demo_data(db))


@router.post("/run", response_model=IngestionReport)
def run_ingestion(
    payload: IngestionRequest, superuser: SuperUser, db: DbSession
) -> IngestionReport:
    try:
        scraper = get_scraper(payload.source)
    except KeyError as exc:
        raise NotFoundError(f"Unknown ingestion source {payload.source!r}") from exc
    report = IngestionService(db).ingest(scraper, embed=payload.embed)
    return IngestionReport(**report.to_dict())
