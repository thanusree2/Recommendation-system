"""Patient profile endpoint tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_profile_requires_auth(client: TestClient) -> None:
    response = client.get("/api/v1/profile")
    assert response.status_code == 401


def test_get_profile_creates_default(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/profile", headers=auth_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["user_id"] >= 1
    assert body["preferred_language"] == "en"
    assert body["consent_settings"] == {}


def test_update_profile(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.put(
        "/api/v1/profile",
        headers=auth_headers,
        json={
            "date_of_birth": "1990-05-10",
            "gender": "female",
            "location": "Pune, India",
            "preferred_language": "mr",
            "conditions": "hypertension",
            "allergies": "penicillin",
            "consent_settings": {"share_with_ai": True, "store_reports": True},
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["date_of_birth"] == "1990-05-10"
    assert body["conditions"] == "hypertension"
    assert body["consent_settings"]["share_with_ai"] is True

    fetched = client.get("/api/v1/profile", headers=auth_headers)
    assert fetched.status_code == 200
    assert fetched.json()["location"] == "Pune, India"
