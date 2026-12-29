"""Tests for safety-first symptom assessment."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.services.safety_service import assess_symptoms


def test_emergency_red_flag_wins() -> None:
    result = assess_symptoms("crushing chest pain and shortness of breath")
    assert result.urgency == "emergency"
    assert result.emergency_warning is not None
    assert "Chest pain" in " ".join(result.concerns)
    assert result.recommended_specialty == "Cardiology"
    assert "emergency" in result.next_steps[0].lower()


def test_emergency_takes_precedence_over_mild_context() -> None:
    result = assess_symptoms("mild headache but sudden face drooping and slurred speech")
    assert result.urgency == "emergency"
    assert result.recommended_specialty == "Neurology"


def test_negated_red_flag_does_not_trigger() -> None:
    result = assess_symptoms("no chest pain, just a mild sore throat and runny nose")
    assert result.urgency == "low"
    assert result.emergency_warning is None


def test_moderate_and_high_levels() -> None:
    moderate = assess_symptoms("fever and vomiting for two days")
    assert moderate.urgency == "moderate"

    high = assess_symptoms("severe abdominal pain since last night")
    assert high.urgency == "high"
    assert high.recommended_specialty == "Gastroenterology"


def test_severity_escalates_but_never_lowers() -> None:
    bumped = assess_symptoms("mild headache", severity="severe")
    assert bumped.urgency == "moderate"

    unchanged = assess_symptoms("chest pain", severity="mild")
    assert unchanged.urgency == "emergency"


def test_disclaimer_always_present() -> None:
    result = assess_symptoms("feeling tired")
    assert "not a diagnosis" in result.disclaimer


def test_api_emergency_assessment(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/assessments",
        json={"symptoms_text": "chest pain and difficulty breathing"},
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["urgency"] == "emergency"
    assert data["emergency_warning"]
    assert data["disclaimer"]
    assert data["recommended_specialty"] == "Cardiology"
    assert data["next_steps"]


def test_api_requires_auth(client: TestClient) -> None:
    response = client.post(
        "/api/v1/assessments", json={"symptoms_text": "headache"}
    )
    assert response.status_code == 401


def test_api_blank_symptoms(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/assessments",
        json={"symptoms_text": "   "},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_history_and_owner_scope(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = client.post(
        "/api/v1/assessments",
        json={"symptoms_text": "sore throat and runny nose", "severity": "mild"},
        headers=auth_headers,
    )
    assert created.status_code == 201, created.text
    assessment_id = created.json()["id"]
    assert created.json()["urgency"] == "low"

    listing = client.get("/api/v1/assessments", headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["count"] == 1

    other = {"email": "other2@example.com", "password": "StrongPass123", "full_name": "Other"}
    assert client.post("/api/v1/auth/register", json=other).status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": other["email"], "password": other["password"]},
    )
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get(
        f"/api/v1/assessments/{assessment_id}", headers=other_headers
    ).status_code == 404
