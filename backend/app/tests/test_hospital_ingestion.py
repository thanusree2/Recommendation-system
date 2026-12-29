"""BeautifulSoup hospital-directory extraction and ingestion tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.scrapers.hospital_directory import DemoHospitalScraper


def test_demo_hospital_scraper_extracts_fields() -> None:
    records = DemoHospitalScraper().fetch()

    assert len(records) == 3
    by_id = {record.external_id: record for record in records}
    riverside = by_id["demo-hospital-riverside"]
    assert riverside.title == "Demo Riverside Hospital"
    assert riverside.resource_type == "hospital"
    assert riverside.address == "12 Demo Avenue"
    assert riverside.city == "Pune"
    assert riverside.state == "Maharashtra"
    assert riverside.country == "India"
    assert riverside.contact == "+91-00000-00001"
    assert riverside.specialty == "General Medicine"
    assert riverside.website == (
        "https://example.invalid/demo/hospitals/riverside"
    )
    assert riverside.booking_url == (
        "https://example.invalid/demo/booking/demo-hospital-riverside"
    )
    assert riverside.accepting_new_patients is True
    assert riverside.provenance_status == "synthetic_demo"
    assert "hospital" in riverside.tags
    assert by_id["demo-hospital-green-valley"].accepting_new_patients is False


def test_hospital_source_is_listed(client: TestClient) -> None:
    response = client.get("/api/v1/ingestion/sources")
    assert response.status_code == 200, response.text
    sources = response.json()["sources"]
    names = {source["name"] for source in sources}
    assert "Demo Hospital Directory (synthetic)" in names


def test_hospital_ingestion_persists_directory_fields(
    client: TestClient, superuser_headers: dict[str, str]
) -> None:
    first = client.post(
        "/api/v1/ingestion/run",
        json={"source": "demo_hospitals", "embed": False},
        headers=superuser_headers,
    )
    assert first.status_code == 200, first.text
    report = first.json()
    assert report["seen"] == 3
    assert report["created"] == 3
    assert report["skipped"] == 0
    assert report["errors"] == []

    second = client.post(
        "/api/v1/ingestion/run",
        json={"source": "demo_hospitals", "embed": False},
        headers=superuser_headers,
    )
    assert second.status_code == 200, second.text
    assert second.json()["created"] == 0
    assert second.json()["skipped"] == 3

    listing = client.get(
        "/api/v1/resources",
        params={"resource_type": "hospital", "q": "Demo Riverside"},
    )
    assert listing.status_code == 200, listing.text
    data = listing.json()
    assert data["count"] == 1
    item = data["items"][0]
    assert item["title"] == "Demo Riverside Hospital"
    assert item["address"] == "12 Demo Avenue"
    assert item["city"] == "Pune"
    assert item["contact"] == "+91-00000-00001"
    assert item["booking_url"].endswith(
        "/demo/booking/demo-hospital-riverside"
    )
    assert item["accepting_new_patients"] is True
    assert item["provenance_status"] == "synthetic_demo"
    assert item["source_name"] == "Demo Hospital Directory (synthetic)"


def test_hospital_ingestion_requires_superuser(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/ingestion/run",
        json={"source": "demo_hospitals"},
        headers=auth_headers,
    )
    assert response.status_code == 403
