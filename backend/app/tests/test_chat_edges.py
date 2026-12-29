"""Chat/RAG edge cases and provider fallback."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.ai.provider import MockLLMProvider, get_llm_provider
from app.ai.rag import RagService
from app.core.config import get_settings
from app.services.safety_service import assess_symptoms


class _FailingProvider:
    name = "broken"

    def generate(self, **kwargs):
        raise RuntimeError("provider down")


def test_chat_without_resources_is_honest(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    conversation_id = client.post(
        "/api/v1/chat/conversations", json={}, headers=auth_headers
    ).json()["id"]
    reply = client.post(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        json={"content": "blood pressure"},
        headers=auth_headers,
    )
    assert reply.status_code == 200, reply.text
    data = reply.json()
    assert data["sources"] == []
    assert "could not find" in data["message"]["content"].lower()
    assert "not a diagnosis" in data["message"]["content"]


def test_custom_conversation_title_is_preserved(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    conversation_id = client.post(
        "/api/v1/chat/conversations",
        json={"title": "My custom title"},
        headers=auth_headers,
    ).json()["id"]
    client.post(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        json={"content": "hello"},
        headers=auth_headers,
    )
    detail = client.get(
        f"/api/v1/chat/conversations/{conversation_id}", headers=auth_headers
    ).json()
    assert detail["title"] == "My custom title"


def test_default_title_is_truncated(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    conversation_id = client.post(
        "/api/v1/chat/conversations", json={}, headers=auth_headers
    ).json()["id"]
    client.post(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        json={"content": "blood pressure " * 10},
        headers=auth_headers,
    )
    detail = client.get(
        f"/api/v1/chat/conversations/{conversation_id}", headers=auth_headers
    ).json()
    assert len(detail["title"]) == 60


def test_unknown_conversation(client: TestClient, auth_headers: dict[str, str]) -> None:
    assert client.get(
        "/api/v1/chat/conversations/999999", headers=auth_headers
    ).status_code == 404


def test_sources_are_ranked(
    client: TestClient, auth_headers: dict[str, str], seeded_resources: int
) -> None:
    conversation_id = client.post(
        "/api/v1/chat/conversations", json={}, headers=auth_headers
    ).json()["id"]
    reply = client.post(
        f"/api/v1/chat/conversations/{conversation_id}/messages",
        json={"content": "heart healthy diet and blood pressure"},
        headers=auth_headers,
    )
    assert reply.status_code == 200, reply.text
    sources = reply.json()["sources"]
    assert sources
    scores = [source["score"] for source in sources]
    assert scores == sorted(scores, reverse=True)


def test_rag_service_falls_back_when_provider_fails() -> None:
    rag = RagService()
    rag.provider = _FailingProvider()
    answer, provider = rag.answer(
        question="headache", items=[], safety=assess_symptoms("headache")
    )
    assert provider == "mock_fallback"
    assert "could not find" in answer.lower()
    assert "not a diagnosis" in answer


def test_llm_factory_falls_back_without_configuration(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "openai_compatible")
    monkeypatch.setattr(settings, "llm_base_url", None)
    monkeypatch.setattr(settings, "llm_api_key", None)
    assert isinstance(get_llm_provider(), MockLLMProvider)
