"""Tests for scraper ingestion (offline fixture source)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_list_sources(client: TestClient) -> None:
    response = client.get("/api/v1/ingestion/sources")
    assert response.status_code == 200, response.text
    names = [source["name"] for source in response.json()["sources"]]
    assert "Demo HTML fixture" in names


def test_run_requires_superuser(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/ingestion/run",
        json={"source": "demo_html"},
        headers=auth_headers,
    )
    assert response.status_code == 403
    assert response.json()["code"] == "forbidden"


def test_unknown_source(client: TestClient, superuser_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/v1/ingestion/run",
        json={"source": "does_not_exist"},
        headers=superuser_headers,
    )
    assert response.status_code == 404


def test_ingestion_is_idempotent(
    client: TestClient, superuser_headers: dict[str, str]
) -> None:
    first = client.post(
        "/api/v1/ingestion/run",
        json={"source": "demo_html", "embed": True},
        headers=superuser_headers,
    )
    assert first.status_code == 200, first.text
    report = first.json()
    assert report["seen"] == 2
    assert report["created"] == 2
    assert report["skipped"] == 0
    assert report["errors"] == []
    assert report["embedding_model"].startswith("hashing-v1-")

    second = client.post(
        "/api/v1/ingestion/run",
        json={"source": "demo_html"},
        headers=superuser_headers,
    )
    assert second.status_code == 200, second.text
    assert second.json()["created"] == 0
    assert second.json()["skipped"] == 2

    listing = client.get("/api/v1/resources", params={"resource_type": "article"})
    assert listing.status_code == 200, listing.text
    data = listing.json()
    assert data["count"] == 2
    titles = {item["title"] for item in data["items"]}
    assert "Demo Article: Sleep and Health" in titles
    assert all(item["provenance_status"] == "synthetic_demo" for item in data["items"])
    assert all(item["source_name"] == "Demo HTML fixture" for item in data["items"])
    assert all(
        item["website"].startswith("https://example.invalid/demo/")
        for item in data["items"]
    )
