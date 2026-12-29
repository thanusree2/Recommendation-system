"""Scraper registry.

Register a new source factory here.  Real sources must set an explicit
license/attribution and should default to ``unverified`` provenance.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.scrapers.base import BaseScraper
from app.scrapers.hospital_directory import DemoHospitalScraper
from app.scrapers.html import DemoHtmlScraper

_SCRAPERS: dict[str, Callable[[], BaseScraper]] = {
    "demo_html": DemoHtmlScraper,
    "demo_hospitals": DemoHospitalScraper,
}


def available_sources() -> list[dict[str, Any]]:
    return [factory().metadata() for factory in _SCRAPERS.values()]


def get_scraper(name: str) -> BaseScraper:
    try:
        factory = _SCRAPERS[name]
    except KeyError as exc:
        raise KeyError(f"Unknown scraper source {name!r}") from exc
    return factory()
