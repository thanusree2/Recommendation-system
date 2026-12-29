"""LLM providers for retrieval-augmented answers.

Default is a deterministic offline ``mock`` provider so the whole platform runs
without network access or API keys.  An OpenAI-compatible provider can be
enabled via environment settings; failures fall back to the mock provider and
the response reports which provider actually ran.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = (
    "You are a cautious health-information assistant. Use only the supplied "
    "knowledge-base context. Give a brief explanation, 2-4 practical "
    "condition-relevant suggestions, and mention relevant video or doctor "
    "resources by their [n] numbers when present. State when the user should "
    "seek professional or emergency care. Never diagnose, prescribe, or claim "
    "certainty. Do not invent resource titles, links, videos, doctors, or "
    "facts not present in the context. Cite context items by [n] and recommend "
    "professional care."
)


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def generate(
        self,
        *,
        question: str,
        contexts: list[dict[str, Any]],
        urgency: str,
        emergency: bool,
    ) -> str:
        raise NotImplementedError


class MockLLMProvider(LLMProvider):
    name = "mock"

    def generate(
        self,
        *,
        question: str,
        contexts: list[dict[str, Any]],
        urgency: str,
        emergency: bool,
    ) -> str:
        if not contexts:
            return (
                "I could not find a matching resource in the knowledge base. "
                "Try different words, or consult a clinician for personal advice."
            )

        lines = ["Here are knowledge-base resources that may be relevant:"]
        for index, context in enumerate(contexts, start=1):
            summary = (context.get("summary") or "").strip()
            source = context.get("source_name") or "Unknown source"
            resource_type = context.get("resource_type") or "resource"
            suffix = f": {summary}" if summary else ""
            lines.append(
                f"[{index}] [{resource_type}] {context['title']}{suffix} "
                f"(Source: {source})"
            )

        videos = [
            (index, context)
            for index, context in enumerate(contexts, start=1)
            if context.get("resource_type") == "video"
        ]
        clinicians = [
            (index, context)
            for index, context in enumerate(contexts, start=1)
            if context.get("resource_type") == "doctor"
        ]
        if videos:
            lines.append(
                "Video resources: "
                + ", ".join(f"[{index}] {context['title']}" for index, context in videos)
            )
        if clinicians:
            lines.append(
                "Clinician resources: "
                + ", ".join(
                    f"[{index}] {context['title']}"
                    for index, context in clinicians
                )
            )
        lines.append(
            "These are general educational suggestions, not a diagnosis. "
            "Discuss changes with a qualified clinician."
        )
        return "\n".join(lines)


class OpenAICompatibleProvider(LLMProvider):
    name = "openai_compatible"

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.llm_base_url or not settings.llm_api_key:
            raise ValueError(
                "LLM_PROVIDER is openai_compatible but LLM_BASE_URL/LLM_API_KEY "
                "are not configured"
            )
        self.base_url = settings.llm_base_url.rstrip("/")
        self.api_key = settings.llm_api_key
        self.model = settings.llm_model

    def _context_block(self, contexts: list[dict[str, Any]]) -> str:
        if not contexts:
            return "(no matching knowledge-base context)"
        blocks = []
        for index, context in enumerate(contexts, start=1):
            lines = [
                f"[{index}] {context['title']} "
                f"(type: {context.get('resource_type') or 'unknown'}; "
                f"source: {context.get('source_name') or 'unknown'})",
                f"Summary: {context.get('summary') or '(none)'}",
            ]
            if context.get("website"):
                lines.append(f"Website: {context['website']}")
            if context.get("booking_url"):
                lines.append(f"Booking: {context['booking_url']}")
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks)

    def generate(
        self,
        *,
        question: str,
        contexts: list[dict[str, Any]],
        urgency: str,
        emergency: bool,
    ) -> str:
        user_prompt = (
            f"Question: {question}\n"
            f"Screening urgency: {urgency}\n"
            f"Emergency suspected: {emergency}\n"
            f"Knowledge-base context:\n{self._context_block(contexts)}"
        )
        response = httpx.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.2,
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        return payload["choices"][0]["message"]["content"]


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider.strip().lower() in {"openai", "openai_compatible"}:
        try:
            return OpenAICompatibleProvider()
        except ValueError as exc:
            logger.warning("LLM provider unavailable (%s); using mock", exc)
    return MockLLMProvider()

