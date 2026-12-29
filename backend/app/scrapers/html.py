"""Generic HTML scraper.

Works with a local file (used in tests) or an HTTP(S) URL.  A real deployment
must only target sources whose license/terms permit crawling; the scraper does
not bypass authentication, paywalls, or robots restrictions.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.scrapers.base import BaseScraper, ScrapedResource

_SLUG_RE = re.compile(r"[^a-z0-9]+")


class HtmlScraper(BaseScraper):
    def __init__(
        self,
        *,
        name: str,
        location: str,
        base_url: str | None = None,
        resource_type: str = "article",
        item_selector: str = "article",
        title_selector: str = "h2",
        summary_selector: str = "p",
        link_selector: str = "a",
        provenance_status: str = "unverified",
        language: str = "en",
        license: str | None = None,
        attribution: str | None = None,
        notes: str | None = None,
    ) -> None:
        self.name = name
        self.location = location
        self.base_url = base_url or location
        self.source_type = "html"
        self.resource_type = resource_type
        self.item_selector = item_selector
        self.title_selector = title_selector
        self.summary_selector = summary_selector
        self.link_selector = link_selector
        self.provenance_status = provenance_status
        self.language = language
        self.license = license
        self.attribution = attribution
        self.notes = notes

    def _read(self) -> str:
        if self.location.startswith(("http://", "https://")):
            import httpx

            response = httpx.get(
                self.location,
                timeout=20,
                headers={"User-Agent": "healthcare-recommender/0.1 (+educational)"},
            )
            response.raise_for_status()
            return response.text
        return Path(self.location).read_text(encoding="utf-8")

    @staticmethod
    def _external_id(href: str | None, title: str) -> str:
        if href:
            tail = href.rstrip("/").split("/")[-1]
            if tail:
                return tail
        slug = _SLUG_RE.sub("-", title.lower()).strip("-")
        return slug or "resource"

    def fetch(self) -> list[ScrapedResource]:
        soup = BeautifulSoup(self._read(), "html.parser")
        records: list[ScrapedResource] = []
        for node in soup.select(self.item_selector):
            title_node = node.select_one(self.title_selector)
            if title_node is None:
                continue
            title = title_node.get_text(" ", strip=True)
            if not title:
                continue
            summary_node = node.select_one(self.summary_selector)
            link_node = node.select_one(self.link_selector)
            href = link_node.get("href") if link_node is not None else None
            website = urljoin(self.base_url, href) if href else self.base_url

            records.append(
                ScrapedResource(
                    external_id=self._external_id(href, title),
                    title=title,
                    resource_type=self.resource_type,
                    summary=summary_node.get_text(" ", strip=True)
                    if summary_node is not None
                    else None,
                    website=website,
                    language=self.language,
                    provenance_status=self.provenance_status,
                )
            )
        return records


DEMO_FIXTURE = Path(__file__).with_name("fixtures") / "demo_articles.html"


class DemoHtmlScraper(HtmlScraper):
    """Parses a bundled, fully synthetic HTML fixture (no network)."""

    def __init__(self) -> None:
        super().__init__(
            name="Demo HTML fixture",
            location=str(DEMO_FIXTURE),
            base_url="https://example.invalid/demo",
            provenance_status="synthetic_demo",
            license="Synthetic demo content",
            attribution="Generated locally for testing; not real medical content.",
            notes="Offline fixture used to demonstrate the ingestion pipeline.",
        )
