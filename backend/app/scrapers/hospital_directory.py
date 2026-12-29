"""BeautifulSoup hospital-directory scraper.

The parser is configurable so a deployment can point it at a hospital directory
whose terms and license permit extraction.  The bundled fixture is synthetic
only; it demonstrates every field without inventing a real facility.

Extraction is deliberately separated from ingestion: this module only produces
``ScrapedResource`` records.  Validation, embeddings, deduplication, and
provenance persistence happen in ``app.services.ingestion_service``.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from app.scrapers.base import BaseScraper, ScrapedResource

_SLUG_RE = re.compile(r"[^a-z0-9]+")
_TRUE_VALUES = {"1", "accepting", "open", "true", "yes"}
_FALSE_VALUES = {"0", "closed", "false", "no", "not accepting"}


class HospitalDirectoryScraper(BaseScraper):
    """Extract facility records from HTML using CSS selectors.

    Only use this against sources you are allowed to crawl.  It does not bypass
    authentication, paywalls, or robots restrictions, and every record defaults
    to ``unverified`` provenance.
    """

    def __init__(
        self,
        *,
        name: str,
        location: str,
        base_url: str | None = None,
        item_selector: str = "article.hospital-card",
        title_selector: str = ".hospital-name",
        summary_selector: str = ".hospital-summary",
        body_selector: str = ".hospital-body",
        address_selector: str = ".hospital-address",
        city_selector: str = ".hospital-city",
        state_selector: str = ".hospital-state",
        country_selector: str = ".hospital-country",
        contact_selector: str = ".hospital-contact",
        specialty_selector: str = ".hospital-specialty",
        website_selector: str = ".hospital-website",
        booking_selector: str = ".hospital-booking",
        accepting_selector: str = ".hospital-accepting",
        external_id_attr: str = "data-external-id",
        resource_type_attr: str = "data-resource-type",
        accepting_attr: str = "data-accepting",
        tags_attr: str = "data-tags",
        default_resource_type: str = "hospital",
        default_city: str | None = None,
        default_state: str | None = None,
        default_country: str | None = None,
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
        self.item_selector = item_selector
        self.title_selector = title_selector
        self.summary_selector = summary_selector
        self.body_selector = body_selector
        self.address_selector = address_selector
        self.city_selector = city_selector
        self.state_selector = state_selector
        self.country_selector = country_selector
        self.contact_selector = contact_selector
        self.specialty_selector = specialty_selector
        self.website_selector = website_selector
        self.booking_selector = booking_selector
        self.accepting_selector = accepting_selector
        self.external_id_attr = external_id_attr
        self.resource_type_attr = resource_type_attr
        self.accepting_attr = accepting_attr
        self.tags_attr = tags_attr
        self.default_resource_type = default_resource_type
        self.default_city = default_city
        self.default_state = default_state
        self.default_country = default_country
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
    def _text(node: Tag, selector: str) -> str | None:
        found = node.select_one(selector)
        if found is None:
            return None
        text = found.get_text(" ", strip=True)
        return text or None

    @staticmethod
    def _href(node: Tag, selector: str) -> str | None:
        found = node.select_one(selector)
        if found is None:
            return None
        value = found.get("href")
        return value.strip() if isinstance(value, str) and value.strip() else None

    @staticmethod
    def _bool_value(value: str | None) -> bool | None:
        if value is None:
            return None
        normalized = " ".join(value.lower().split())
        if normalized in _TRUE_VALUES:
            return True
        if normalized in _FALSE_VALUES:
            return False
        return None

    @staticmethod
    def _external_id(href: str | None, title: str) -> str:
        if href:
            tail = href.rstrip("/").split("/")[-1]
            if tail:
                return tail
        slug = _SLUG_RE.sub("-", title.lower()).strip("-")
        return slug or "hospital"

    def fetch(self) -> list[ScrapedResource]:
        soup = BeautifulSoup(self._read(), "html.parser")
        records: list[ScrapedResource] = []

        for node in soup.select(self.item_selector):
            title = self._text(node, self.title_selector)
            if not title:
                continue

            website_href = self._href(node, self.website_selector)
            booking_href = self._href(node, self.booking_selector)
            external_id = node.get(self.external_id_attr)
            if not isinstance(external_id, str) or not external_id.strip():
                external_id = self._external_id(
                    booking_href or website_href, title
                )
            resource_type = node.get(self.resource_type_attr)
            if not isinstance(resource_type, str) or not resource_type.strip():
                resource_type = self.default_resource_type

            accepting_text = node.get(self.accepting_attr)
            if not isinstance(accepting_text, str) or not accepting_text.strip():
                accepting_text = self._text(node, self.accepting_selector)
            accepting = self._bool_value(accepting_text)

            raw_tags = node.get(self.tags_attr)
            tags = [
                tag.strip()
                for tag in (raw_tags.split(",") if isinstance(raw_tags, str) else [])
                if tag.strip()
            ]
            city = self._text(node, self.city_selector) or self.default_city
            for tag in (resource_type, city):
                if tag and tag not in tags:
                    tags.append(tag)

            records.append(
                ScrapedResource(
                    external_id=external_id.strip(),
                    title=title,
                    resource_type=resource_type.strip().lower(),
                    summary=self._text(node, self.summary_selector),
                    body=self._text(node, self.body_selector),
                    specialty=self._text(node, self.specialty_selector),
                    address=self._text(node, self.address_selector),
                    city=city,
                    state=self._text(node, self.state_selector)
                    or self.default_state,
                    country=self._text(node, self.country_selector)
                    or self.default_country,
                    contact=self._text(node, self.contact_selector),
                    website=urljoin(self.base_url, website_href)
                    if website_href
                    else None,
                    booking_url=urljoin(self.base_url, booking_href)
                    if booking_href
                    else None,
                    accepting_new_patients=accepting,
                    language=self.language,
                    tags=tuple(tags),
                    provenance_status=self.provenance_status,
                )
            )

        return records


DEMO_HOSPITAL_FIXTURE = (
    Path(__file__).with_name("fixtures") / "demo_hospitals.html"
)


class DemoHospitalScraper(HospitalDirectoryScraper):
    """Parses a bundled, fully synthetic hospital-directory fixture."""

    def __init__(self) -> None:
        super().__init__(
            name="Demo Hospital Directory (synthetic)",
            location=str(DEMO_HOSPITAL_FIXTURE),
            base_url="https://example.invalid/demo",
            provenance_status="synthetic_demo",
            license="Synthetic demo content",
            attribution=(
                "Generated locally for testing; not real hospital data."
            ),
            notes=(
                "Offline HTML fixture used to demonstrate BeautifulSoup "
                "hospital extraction."
            ),
        )
