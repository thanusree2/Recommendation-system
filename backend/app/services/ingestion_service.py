"""Validation, embedding, persistence, and audit for scraped records."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.resource import HealthcareResource, ResourceSource
from app.scrapers.base import BaseScraper
from app.services.audit_service import record_audit
from app.services.embedding_service import get_embedder


@dataclass
class IngestReport:
    source: str
    seen: int = 0
    created: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)
    embedding_model: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "seen": self.seen,
            "created": self.created,
            "skipped": self.skipped,
            "errors": self.errors,
            "embedding_model": self.embedding_model,
        }


class IngestionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get_or_create_source(self, scraper: BaseScraper) -> ResourceSource:
        source = self.db.execute(
            select(ResourceSource).where(ResourceSource.name == scraper.name)
        ).scalar_one_or_none()
        if source is None:
            source = ResourceSource(
                name=scraper.name,
                source_type=scraper.source_type,
                base_url=scraper.base_url,
                license=scraper.license,
                attribution=scraper.attribution,
                notes=scraper.notes,
            )
            self.db.add(source)
            self.db.flush()
        else:
            source.source_type = scraper.source_type
            source.base_url = scraper.base_url
            source.license = scraper.license
            source.attribution = scraper.attribution
            source.notes = scraper.notes
        return source

    def ingest(self, scraper: BaseScraper, *, embed: bool = True) -> IngestReport:
        source = self._get_or_create_source(scraper)
        records = scraper.fetch()
        report = IngestReport(source=scraper.name, seen=len(records))
        embedder = get_embedder() if embed else None
        if embedder is not None:
            report.embedding_model = embedder.model_name

        for record in records:
            if not record.external_id or not record.title.strip():
                report.errors.append("record missing external_id or title")
                continue
            exists = self.db.execute(
                select(HealthcareResource.id).where(
                    HealthcareResource.source_id == source.id,
                    HealthcareResource.external_id == record.external_id,
                )
            ).first()
            if exists:
                report.skipped += 1
                continue

            resource = HealthcareResource(
                source_id=source.id,
                **record.to_fields(),
            )
            if embedder is not None:
                resource.embedding = embedder.embed(resource.to_candidate_text())
                resource.embedding_model = embedder.model_name
                resource.embedding_dim = embedder.dimension
            self.db.add(resource)
            report.created += 1

        self.db.commit()
        record_audit(
            self.db,
            action="ingestion.run",
            entity="resource_source",
            entity_id=source.id,
            detail={
                "seen": report.seen,
                "created": report.created,
                "skipped": report.skipped,
                "errors": len(report.errors),
            },
        )
        return report
