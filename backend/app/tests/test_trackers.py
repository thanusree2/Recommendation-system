"""Tests for health trackers."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def test_tracker_requires_auth(client: TestClient) -> None:
    response = client.post("/api/v1/trackers", json={"tracker_type": "weight"})
    assert response.status_code == 401


def test_tracker_lifecycle(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = client.post(
        "/api/v1/trackers",
        json={"tracker_type": "Weight", "unit": "kg", "target": "70"},
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text
    tracker = created.json()
    assert tracker["tracker_type"] == "weight"
    assert tracker["entry_count"] == 0
    tracker_id = tracker["id"]

    first = client.post(
        f"/api/v1/trackers/{tracker_id}/entries",
        json={"value": 72.5, "recorded_at": "2026-12-01T08:00:00"},
        headers=auth_headers,
    )
    assert first.status_code == 201, first.text
    second = client.post(
        f"/api/v1/trackers/{tracker_id}/entries",
        json={"value": 71.0, "note": "morning", "recorded_at": "2026-12-02T08:00:00"},
        headers=auth_headers,
    )
    assert second.status_code == 201, second.text

    entries = client.get(
        f"/api/v1/trackers/{tracker_id}/entries", headers=auth_headers
    )
    assert entries.status_code == 200, entries.text
    assert entries.json()["count"] == 2
    assert entries.json()["items"][0]["value"] == 71.0

    summary = client.get(
        f"/api/v1/trackers/{tracker_id}/summary", headers=auth_headers
    )
    assert summary.status_code == 200, summary.text
    stats = summary.json()
    assert stats["count"] == 2
    assert stats["average"] == pytest.approx(71.75)
    assert stats["minimum"] == 71.0
    assert stats["maximum"] == 72.5
    assert stats["latest_value"] == 71.0

    listing = client.get("/api/v1/trackers", headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["items"][0]["entry_count"] == 2
    assert listing.json()["items"][0]["latest_value"] == 71.0

    patched = client.patch(
        f"/api/v1/trackers/{tracker_id}",
        json={"is_enabled": False, "target": "68"},
        headers=auth_headers,
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["is_enabled"] is False
    assert patched.json()["target"] == "68"

    deleted_entry = client.delete(
        f"/api/v1/trackers/{tracker_id}/entries/{first.json()['id']}",
        headers=auth_headers,
    )
    assert deleted_entry.status_code == 204
    assert client.get(
        f"/api/v1/trackers/{tracker_id}/summary", headers=auth_headers
    ).json()["count"] == 1

    assert client.delete(
        f"/api/v1/trackers/{tracker_id}", headers=auth_headers
    ).status_code == 204
    assert client.get(
        f"/api/v1/trackers/{tracker_id}", headers=auth_headers
    ).status_code == 404


def test_invalid_tracker_type(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/trackers", json={"tracker_type": "9bad"}, headers=auth_headers
    )
    assert response.status_code == 422


def test_tracker_owner_scoping(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    tracker_id = client.post(
        "/api/v1/trackers", json={"tracker_type": "steps"}, headers=auth_headers
    ).json()["id"]

    other = {"email": "tracker_other@example.com", "password": "StrongPass123", "full_name": "Other"}
    assert client.post("/api/v1/auth/register", json=other).status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": other["email"], "password": other["password"]},
    )
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert client.get(
        f"/api/v1/trackers/{tracker_id}", headers=other_headers
    ).status_code == 404
    assert client.post(
        f"/api/v1/trackers/{tracker_id}/entries",
        json={"value": 1},
        headers=other_headers,
    ).status_code == 404
