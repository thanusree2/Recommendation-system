"""Scraper contracts and record type.

Scrapers only *extract* data; ingestion (validation, embedding, persistence,
audit) lives in ``app.services.ingestion_service``.  Every scraped record
defaults to ``unverified`` provenance, never ``verified``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ScrapedResource:
    external_id: str
    title: str
    resource_type: str = "article"
    summary: str | None = None
    body: str | None = None
    specialty: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    contact: str | None = None
    website: str | None = None
    video_url: str | None = None
    booking_url: str | None = None
    accepting_new_patients: bool | None = None
    language: str = "en"
    tags: tuple[str, ...] = field(default_factory=tuple)
    provenance_status: str = "unverified"

    def to_fields(self) -> dict[str, Any]:
        return {
            "external_id": self.external_id,
            "title": self.title,
            "resource_type": self.resource_type,
            "summary": self.summary,
            "body": self.body,
            "specialty": self.specialty,
            "address": self.address,
            "city": self.city,
            "state": self.state,
            "country": self.country,
            "contact": self.contact,
            "website": self.website,
            "video_url": self.video_url,
            "booking_url": self.booking_url,
            "accepting_new_patients": self.accepting_new_patients,
            "language": self.language,
            "tags": list(self.tags),
            "provenance_status": self.provenance_status,
        }


class BaseScraper(ABC):
    """A configured source of healthcare records."""

    name: str
    source_type: str = "html"
    base_url: str | None = None
    license: str | None = None
    attribution: str | None = None
    notes: str | None = None

    @abstractmethod
    def fetch(self) -> list[ScrapedResource]:
        raise NotImplementedError

    def metadata(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "source_type": self.source_type,
            "base_url": self.base_url,
            "license": self.license,
            "attribution": self.attribution,
            "notes": self.notes,
        }
