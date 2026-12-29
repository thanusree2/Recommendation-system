"""Tests for the AI assistant (conversation + RAG)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.ai.provider import MockLLMProvider


def test_requires_auth(client: TestClient) -> None:
    response = client.post("/api/v1/chat/conversations", json={})
    assert response.status_code == 401


def test_create_and_reply_with_sources(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    created = client.post(
        "/api/v1/chat/conversations", json={}, headers=auth_headers
    )
    assert created.status_code == 201, created.text
    conversation_id = created.json()["id"]
    assert created.json()["title"] == "New conversation"

    reply = client.post(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        json={"content": "high blood pressure and heart healthy diet"},
        headers=auth_headers,
    )
    assert reply.status_code == 200, reply.text
    data = reply.json()
    assert data["provider"] == "mock"
    assert data["urgency"] == "low"
    assert data["emergency_warning"] is None
    assert data["sources"]
    assert all(
        source["provenance_status"] == "synthetic_demo" for source in data["sources"]
    )
    assert all(source["resource_type"] for source in data["sources"])
    assert all("website" in source for source in data["sources"])
    assert data["message"]["role"] == "assistant"
    assert "[1]" in data["message"]["content"]
    assert "not a diagnosis" in data["message"]["content"]

    detail = client.get(
        f"/api/v1/chat/conversations/{conversation_id}", headers=auth_headers
    )
    assert detail.status_code == 200, detail.text
    conversation = detail.json()
    assert conversation["message_count"] == 2
    assert conversation["title"].startswith("high blood pressure")
    assert [message["role"] for message in conversation["messages"]] == [
        "user",
        "assistant",
    ]

    listing = client.get("/api/v1/chat/conversations", headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["count"] == 1
    assert listing.json()["items"][0]["message_count"] == 2


def test_emergency_reply_is_prefixed_with_warning(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    conversation_id = client.post(
        "/api/v1/chat/conversations", json={}, headers=auth_headers
    ).json()["id"]

    reply = client.post(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        json={"content": "crushing chest pain and difficulty breathing"},
        headers=auth_headers,
    )
    assert reply.status_code == 200, reply.text
    data = reply.json()
    assert data["urgency"] == "emergency"
    assert data["emergency_warning"]
    assert data["message"]["content"].startswith("This may be a medical emergency.")
    assert "not a diagnosis" in data["message"]["content"]


def test_owner_scoping(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    conversation_id = client.post(
        "/api/v1/chat/conversations", json={"title": "My chat"}, headers=auth_headers
    ).json()["id"]

    other = {"email": "chat_other@example.com", "password": "StrongPass123", "full_name": "Other"}
    assert client.post("/api/v1/auth/register", json=other).status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": other["email"], "password": other["password"]},
    )
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert client.get(
        f"/api/v1/chat/conversations/{conversation_id}", headers=other_headers
    ).status_code == 404
    assert client.post(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        json={"content": "hello"},
        headers=other_headers,
    ).status_code == 404


def test_delete_conversation(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    conversation_id = client.post(
        "/api/v1/chat/conversations", json={}, headers=auth_headers
    ).json()["id"]
    response = client.delete(
        f"/api/v1/chat/conversations/{conversation_id}", headers=auth_headers
    )
    assert response.status_code == 204
    assert client.get(
        f"/api/v1/chat/conversations/{conversation_id}", headers=auth_headers
    ).status_code == 404


def test_blank_message_rejected(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    conversation_id = client.post(
        "/api/v1/chat/conversations", json={}, headers=auth_headers
    ).json()["id"]
    response = client.post(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        json={"content": "   "},
        headers=auth_headers,
    )
    assert response.status_code == 422


def test_mock_provider_is_cautious() -> None:
    provider = MockLLMProvider()
    answer = provider.generate(
        question="what should I take?",
        contexts=[],
        urgency="low",
        emergency=False,
    )
    assert "could not find" in answer.lower()
    assert "you have" not in answer.lower()


def test_mock_provider_groups_video_and_doctor_sources() -> None:
    provider = MockLLMProvider()
    answer = provider.generate(
        question="blood pressure resources",
        contexts=[
            {
                "title": "Demo Blood Pressure Video",
                "resource_type": "video",
                "source_name": "demo",
                "summary": "Synthetic video",
            },
            {
                "title": "Demo Cardiologist",
                "resource_type": "doctor",
                "source_name": "demo",
                "summary": "Synthetic doctor",
            },
        ],
        urgency="low",
        emergency=False,
    )
    assert "Video resources: [1]" in answer
    assert "Clinician resources: [2]" in answer
    assert "not a diagnosis" in answer
