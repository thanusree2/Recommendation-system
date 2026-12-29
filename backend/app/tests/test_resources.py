"""Tests for the healthcare resource catalog."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_list_resources(client: TestClient, seeded_resources: int) -> None:
    assert seeded_resources == 28
    response = client.get("/api/v1/resources")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["count"] == 28
    assert all(
        item["provenance_status"] == "synthetic_demo" for item in data["items"]
    )
    assert all(item["source_name"] for item in data["items"])


def test_filter_by_type(client: TestClient, seeded_resources: int) -> None:
    response = client.get("/api/v1/resources", params={"resource_type": "nutrition"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["count"] == 3
    assert {item["resource_type"] for item in data["items"]} == {"nutrition"}


def test_search_text(client: TestClient, seeded_resources: int) -> None:
    response = client.get("/api/v1/resources", params={"q": "asthma"})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["count"] >= 1
    assert any("Asthma" in item["title"] for item in data["items"])


def test_type_counts(client: TestClient, seeded_resources: int) -> None:
    response = client.get("/api/v1/resources/types")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["total"] == 28
    counts = {row["resource_type"]: row["count"] for row in data["counts"]}
    assert counts["article"] == 5
    assert counts["nutrition"] == 3
    assert counts["hospital"] == 1


def test_get_resource_and_missing(client: TestClient, seeded_resources: int) -> None:
    listing = client.get("/api/v1/resources", params={"limit": 1}).json()
    resource_id = listing["items"][0]["id"]

    response = client.get(f"/api/v1/resources/{resource_id}")
    assert response.status_code == 200, response.text
    assert response.json()["id"] == resource_id

    missing = client.get("/api/v1/resources/999999")
    assert missing.status_code == 404
    assert missing.json()["code"] == "not_found"


def test_invalid_resource_type(client: TestClient) -> None:
    response = client.get("/api/v1/resources", params={"resource_type": "spaceship"})
    assert response.status_code == 422
