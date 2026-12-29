"""Retrieval-augmented answer composition."""

from __future__ import annotations

from typing import Any

from app.ai.provider import MockLLMProvider, get_llm_provider
from app.core.logging import get_logger
from app.services.safety_service import DISCLAIMER, EMERGENCY_WARNING, AssessmentResult

logger = get_logger(__name__)


class RagService:
    def __init__(self) -> None:
        self.provider = get_llm_provider()

    def answer(
        self,
        *,
        question: str,
        items: list[dict[str, Any]],
        safety: AssessmentResult,
    ) -> tuple[str, str]:
        contexts = [
            {
                "title": item.get("title") or "Untitled resource",
                "summary": item.get("summary"),
                "resource_type": item.get("resource_type"),
                "source_name": item.get("source_name"),
                "website": item.get("website"),
                "booking_url": item.get("booking_url"),
            }
            for item in items
        ]

        try:
            body = self.provider.generate(
                question=question,
                contexts=contexts,
                urgency=safety.urgency,
                emergency=safety.urgency == "emergency",
            )
            provider_name = self.provider.name
        except Exception as exc:  # noqa: BLE001 - provider/network failure
            logger.warning("LLM provider failed (%s); falling back to mock", exc)
            body = MockLLMProvider().generate(
                question=question,
                contexts=contexts,
                urgency=safety.urgency,
                emergency=safety.urgency == "emergency",
            )
            provider_name = "mock_fallback"

        parts: list[str] = []
        if safety.urgency == "emergency":
            parts.append(EMERGENCY_WARNING)
        elif safety.urgency == "high":
            parts.append(
                "Your symptoms may need prompt medical attention. "
                "Consider contacting a clinician or urgent care today."
            )
        parts.append(body.strip())
        parts.append(DISCLAIMER)
        return "\n\n".join(part for part in parts if part), provider_name
