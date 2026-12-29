"""E-commerce domain adapter (secondary-domain reusability demonstration)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from recommendation_engine.core.types import Candidate


class EcommerceAdapter:
    name = "ecommerce"

    def to_candidates(
        self, records: Iterable[Mapping[str, Any]]
    ) -> list[Candidate]:
        candidates: list[Candidate] = []
        for record in records:
            embedding = record.get("embedding")
            if not embedding:
                continue
            metadata = {
                "product_name": record.get("title") or record.get("name"),
                "category": record.get("category"),
                "price": record.get("price"),
                "brand": record.get("brand"),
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
            context.get("category"),
            context.get("brand"),
        ]
        return " ".join(str(part) for part in parts if part)
