"""Deterministic Top-K ranking.

Ordering rule (used by every backend): **higher score first**, and for equal
scores **item_id ascending**.  This makes ties reproducible and testable.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from recommendation_engine.core.types import Recommendation


def rank_scored(
    scored: Iterable[tuple[str, float, dict[str, Any]]],
    top_k: int,
) -> list[Recommendation]:
    if top_k <= 0:
        return []
    ordered = sorted(scored, key=lambda item: (-item[1], item[0]))
    return [
        Recommendation(item_id=item_id, score=float(score), metadata=metadata)
        for item_id, score, metadata in ordered[:top_k]
    ]
