"""Ingestion and unified-history edge cases."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

import app.scrapers.registry as registry
from app.core.config import get_settings
from app.models.audit import AuditLog
from app.models.resource import HealthcareResource
from app.scrapers.base import BaseScraper, ScrapedResource


class _FakeScraper(BaseScraper):
    name = "Fake Source"
    source_type = "test"

    def __init__(self, records):
        self._records = records

    def fetch(self):
        return list(self._records)


def _register(monkeypatch, source: str, records, name: str = "Fake Source"):
    class _Scraper(_FakeScraper):
        pass

    _Scraper.name = name
    monkeypatch.setitem(registry._SCRAPERS, source, lambda: _Scraper(records))


def test_ingestion_without_embeddings(
    client: TestClient, superuser_headers: dict[str, str], db_session
) -> None:
    response = client.post(
        "/api/v1/ingestion/run",
        json={"source": "demo_html", "embed": False},
        headers=superuser_headers,
    )
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["created"] == 2
    assert report["embedding_model"] is None

    resources = db_session.execute(select(HealthcareResource)).scalars().all()
    assert resources
    assert all(resource.embedding is None for resource in resources)
    assert all(resource.embedding_model is None for resource in resources)


def test_ingestion_records_audit(
    client: TestClient, superuser_headers: dict[str, str], db_session
) -> None:
    client.post(
        "/api/v1/ingestion/run",
        json={"source": "demo_html"},
        headers=superuser_headers,
    )
    log = db_session.execute(
        select(AuditLog)
        .where(AuditLog.action == "ingestion.run")
        .order_by(AuditLog.id.desc())
    ).scalars().first()
    assert log is not None
    assert log.entity == "resource_source"
    assert log.entity_id is not None
    assert log.detail == {"seen": 2, "created": 2, "skipped": 0, "errors": 0}


def test_malformed_scraped_records_are_reported(
    client: TestClient, superuser_headers: dict[str, str], monkeypatch
) -> None:
    _register(
        monkeypatch,
        "fake_malformed",
        [
            ScrapedResource(external_id="", title="No id"),
            ScrapedResource(external_id="x-1", title="   "),
            ScrapedResource(external_id="ok-1", title="Valid record"),
        ],
    )
    response = client.post(
        "/api/v1/ingestion/run",
        json={"source": "fake_malformed", "embed": False},
        headers=superuser_headers,
    )
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["seen"] == 3
    assert report["created"] == 1
    assert report["errors"] == [
        "record missing external_id or title",
        "record missing external_id or title",
    ]


def test_same_external_id_across_sources_is_allowed(
    client: TestClient, superuser_headers: dict[str, str], monkeypatch
) -> None:
    record = ScrapedResource(external_id="shared-1", title="Shared id")
    _register(monkeypatch, "fake_a", [record], name="Source A")
    _register(monkeypatch, "fake_b", [record], name="Source B")

    first = client.post(
        "/api/v1/ingestion/run",
        json={"source": "fake_a", "embed": False},
        headers=superuser_headers,
    ).json()
    second = client.post(
        "/api/v1/ingestion/run",
        json={"source": "fake_b", "embed": False},
        headers=superuser_headers,
    ).json()

    assert first["created"] == 1
    assert second["created"] == 1
    assert second["skipped"] == 0

    listing = client.get("/api/v1/resources", params={"q": "Shared id"}).json()
    assert listing["count"] == 2


# ------------------------------------------------------------------ history
def _pdf_bytes(text: str) -> bytes:
    import fitz

    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    data = document.tobytes()
    document.close()
    return data


def test_history_includes_recommendations_and_reports(
    client: TestClient,
    auth_headers: dict[str, str],
    seeded_resources: int,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path)
    response = client.post(
        "/api/v1/recommendations",
        json={"query_text": "blood pressure", "top_k": 2},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text

    upload = client.post(
        "/api/v1/reports",
        files={"file": ("visit.pdf", _pdf_bytes("HbA1c: 6.0 %"), "application/pdf")},
        headers=auth_headers,
    )
    assert upload.status_code == 201, upload.text

    history = client.get(
        "/api/v1/history", params={"limit": 200}, headers=auth_headers
    ).json()
    by_type = {item["event_type"]: item for item in history["items"]}
    assert {"recommendation", "report"} <= set(by_type)

    recommendation = by_type["recommendation"]
    assert recommendation["title"].startswith("Recommendations: blood pressure")
    assert "backend" in recommendation["detail"]

    report = by_type["report"]
    assert report["title"] == "Report: visit.pdf"
    assert report["detail"] == "processed"


def test_history_tracker_event_detail(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    tracker_id = client.post(
        "/api/v1/trackers",
        json={"tracker_type": "water", "unit": "L"},
        headers=auth_headers,
    ).json()["id"]
    client.post(
        f"/api/v1/trackers/{tracker_id}/entries",
        json={"value": 1.5, "note": "after run"},
        headers=auth_headers,
    )
    items = client.get("/api/v1/history", headers=auth_headers).json()["items"]
    tracker = next(item for item in items if item["event_type"] == "tracker")
    assert tracker["title"] == "water: 1.5 L"
    assert tracker["detail"] == "after run"


def test_history_limit_truncates(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    for text in ("sore throat", "mild headache", "cough"):
        assert client.post(
            "/api/v1/assessments",
            json={"symptoms_text": text},
            headers=auth_headers,
        ).status_code == 201
    history = client.get(
        "/api/v1/history", params={"limit": 2}, headers=auth_headers
    ).json()
    assert history["count"] == 2


@pytest.mark.parametrize("limit", [0, 201])
def test_history_limit_bounds(
    client: TestClient, auth_headers: dict[str, str], limit: int
) -> None:
    response = client.get(
        "/api/v1/history", params={"limit": limit}, headers=auth_headers
    )
    assert response.status_code == 422


def test_history_is_empty_for_new_user(
    client: TestClient, other_user_headers: dict[str, str]
) -> None:
    response = client.get("/api/v1/history", headers=other_user_headers)
    assert response.status_code == 200
    assert response.json() == {"count": 0, "items": []}
