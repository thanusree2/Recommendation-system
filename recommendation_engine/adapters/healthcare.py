"""Healthcare domain adapter.

Converts hospital/clinic/doctor/article/nutrition/fitness/video records into
engine candidates.  The core engine remains unaware of "healthcare".
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from recommendation_engine.core.types import Candidate


class HealthcareAdapter:
    name = "healthcare"

    def to_candidates(
        self, records: Iterable[Mapping[str, Any]]
    ) -> list[Candidate]:
        candidates: list[Candidate] = []
        for record in records:
            embedding = record.get("embedding")
            if not embedding:
                continue
            metadata = {
                "resource_type": record.get("resource_type"),
                "title": record.get("title"),
                "specialty": record.get("specialty"),
                "website": record.get("website"),
                "source_name": record.get("source_name"),
                "provenance_status": record.get("provenance_status"),
                "language": record.get("language"),
            }
            candidates.append(
                Candidate(
                    item_id=str(record["id"]),
                    embedding=embedding,
                    metadata=metadata,
                )
            )
        return candidates

    def build_query_text(self, context: Mapping[str, Any]) -> str:
        parts = [
            context.get("query"),
            context.get("symptoms"),
            context.get("conditions"),
            context.get("specialty"),
            context.get("preferred_language"),
        ]
        return " ".join(str(part) for part in parts if part)
