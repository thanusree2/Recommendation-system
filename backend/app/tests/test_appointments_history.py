"""Tests for appointments and the unified history timeline."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_appointment_requires_auth(client: TestClient) -> None:
    response = client.post(
        "/api/v1/appointments", json={"provider_name": "Demo Clinic"}
    )
    assert response.status_code == 401


def test_appointment_lifecycle(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = client.post(
        "/api/v1/appointments",
        json={
            "provider_name": "Demo Clinic",
            "scheduled_at": "2026-12-10T10:00:00",
            "notes": "Bring previous reports",
        },
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text
    appointment = created.json()
    assert appointment["status"] == "planned"
    appointment_id = appointment["id"]

    patched = client.patch(
        f"/api/v1/appointments/{appointment_id}",
        json={"status": "completed"},
        headers=auth_headers,
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["status"] == "completed"

    listing = client.get("/api/v1/appointments", headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["count"] == 1

    assert client.delete(
        f"/api/v1/appointments/{appointment_id}", headers=auth_headers
    ).status_code == 204
    assert client.get(
        f"/api/v1/appointments/{appointment_id}", headers=auth_headers
    ).status_code == 404


def test_appointment_resource_link(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    resource_id = client.get(
        "/api/v1/resources", params={"resource_type": "hospital"}
    ).json()["items"][0]["id"]

    created = client.post(
        "/api/v1/appointments",
        json={"provider_name": "Demo General Hospital", "resource_id": resource_id},
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text
    assert created.json()["resource_id"] == resource_id

    missing = client.post(
        "/api/v1/appointments",
        json={"provider_name": "Ghost Clinic", "resource_id": 999999},
        headers=auth_headers,
    )
    assert missing.status_code == 404


def test_history_requires_auth(client: TestClient) -> None:
    assert client.get("/api/v1/history").status_code == 401


def test_history_aggregates_events(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    assessment = client.post(
        "/api/v1/assessments",
        json={"symptoms_text": "mild headache"},
        headers=auth_headers,
    )
    assert assessment.status_code == 201, assessment.text

    tracker_id = client.post(
        "/api/v1/trackers", json={"tracker_type": "weight", "unit": "kg"},
        headers=auth_headers,
    ).json()["id"]
    entry = client.post(
        f"/api/v1/trackers/{tracker_id}/entries",
        json={"value": 70.5, "note": "morning weigh-in"},
        headers=auth_headers,
    )
    assert entry.status_code == 201, entry.text

    appointment = client.post(
        "/api/v1/appointments",
        json={"provider_name": "Demo Clinic"},
        headers=auth_headers,
    )
    assert appointment.status_code == 201, appointment.text

    response = client.get("/api/v1/history", headers=auth_headers)
    assert response.status_code == 200, response.text
    data = response.json()
    types = {item["event_type"] for item in data["items"]}
    assert {"assessment", "tracker", "appointment"} <= types

    timestamps = [item["occurred_at"] for item in data["items"]]
    assert timestamps == sorted(timestamps, reverse=True)


def test_history_is_owner_scoped(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    client.post(
        "/api/v1/assessments",
        json={"symptoms_text": "sore throat"},
        headers=auth_headers,
    )

    other = {"email": "history_other@example.com", "password": "StrongPass123", "full_name": "Other"}
    assert client.post("/api/v1/auth/register", json=other).status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": other["email"], "password": other["password"]},
    )
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    response = client.get("/api/v1/history", headers=other_headers)
    assert response.status_code == 200
    assert response.json()["count"] == 0
