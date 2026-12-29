"""Safety rule coverage, negation, escalation, and chat banners."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.services.safety_service import assess_symptoms


@pytest.mark.parametrize(
    "text",
    [
        "chest pain",
        "difficulty breathing",
        "face drooping",
        "suicidal thoughts",
        "severe bleeding",
        "anaphylaxis",
        "sudden severe headache",
    ],
)
def test_emergency_rules(text: str) -> None:
    assert assess_symptoms(text).urgency == "emergency"


@pytest.mark.parametrize(
    "text",
    [
        "high fever",
        "severe abdominal pain",
        "persistent vomiting",
        "sudden vision loss",
        "vaginal bleeding in pregnancy",
    ],
)
def test_high_urgency_rules(text: str) -> None:
    assert assess_symptoms(text).urgency == "high"


@pytest.mark.parametrize(
    "text",
    ["fever", "rash", "dizziness", "ear pain", "burning urination"],
)
def test_moderate_urgency_rules(text: str) -> None:
    assert assess_symptoms(text).urgency == "moderate"


@pytest.mark.parametrize(
    "text",
    ["sore throat", "cough", "fatigue", "runny nose", "mild headache"],
)
def test_low_urgency_rules(text: str) -> None:
    assert assess_symptoms(text).urgency == "low"


@pytest.mark.parametrize(
    "text",
    [
        "denies chest pain",
        "without shortness of breath",
        "no fever and sore throat",
        "not suicidal thoughts",
    ],
)
def test_negated_phrases_do_not_trigger(text: str) -> None:
    assert assess_symptoms(text).urgency == "low"


@pytest.mark.parametrize(
    "text",
    [
        "no chest pain but difficulty breathing",
        "denies chest pain, reports difficulty breathing",
        "no chest pain. difficulty breathing",
        "no chest pain however shortness of breath",
    ],
)
def test_negation_does_not_hide_a_separate_red_flag(text: str) -> None:
    assert assess_symptoms(text).urgency == "emergency"


def test_coordinated_negation_still_applies() -> None:
    result = assess_symptoms("no chest pain or shortness of breath")
    assert result.urgency == "low"


def test_severity_escalation_boundaries() -> None:
    assert assess_symptoms("fever", severity="severe").urgency == "high"
    assert assess_symptoms("sore throat", severity="severe").urgency == "moderate"
    assert assess_symptoms("chest pain", severity="mild").urgency == "emergency"
    assert assess_symptoms("fever", severity="mild").urgency == "moderate"


@pytest.mark.parametrize(
    ("text", "specialty"),
    [
        ("ear pain", "Otolaryngology"),
        ("rash", "Dermatology"),
        ("suicidal thoughts", "Psychiatry"),
        ("burning urination", "Urology"),
        ("I feel odd", "General Medicine"),
    ],
)
def test_specialty_mapping(text: str, specialty: str) -> None:
    assert assess_symptoms(text).recommended_specialty == specialty


def test_concerns_are_unique_and_bounded() -> None:
    result = assess_symptoms(
        "chest pain, shortness of breath, fever, rash, dizziness, cough, fatigue"
    )
    assert len(result.concerns) == len(set(result.concerns))
    assert len(result.concerns) <= 8
    assert result.concerns[0] == "Chest pain or pressure"


def test_unmatched_symptoms_are_transparent() -> None:
    result = assess_symptoms("I feel a bit odd today")
    assert result.urgency == "low"
    assert result.concerns == []
    assert result.recommended_specialty == "General Medicine"
    assert "not a diagnosis" in result.disclaimer


def test_chat_high_urgency_banner(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    conversation_id = client.post(
        "/api/v1/chat/conversations", json={}, headers=auth_headers
    ).json()["id"]
    reply = client.post(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        json={"content": "high fever for three days"},
        headers=auth_headers,
    )
    assert reply.status_code == 200, reply.text
    data = reply.json()
    assert data["urgency"] == "high"
    assert data["emergency_warning"] is None
    assert "prompt medical attention" in data["message"]["content"]
    assert "not a diagnosis" in data["message"]["content"]
