"""Pure-Python sequential backend — the correctness reference.

This implementation is intentionally simple and readable.  It computes each
similarity one candidate at a time using plain loops:

    dot(a, b) = sum(a[i] * b[i])
    |a|       = sqrt(sum(a[i] * a[i]))
    cosine    = dot(a, b) / (|a| * |b|)

It is slow for large inputs but easy to verify by hand, which is exactly why it
serves as the reference for the NumPy and C++ backends.
"""

from __future__ import annotations

import math
import time
from collections.abc import Iterable, Mapping
from typing import Any

from recommendation_engine.core.types import (
    Candidate,
    EngineConfig,
    EngineResult,
    Recommendation,
)
from recommendation_engine.core.validation import prepare_input, validate_config
from recommendation_engine.interfaces.engine import BaseRecommendationEngine
from recommendation_engine.ranking.topk import rank_scored


def _dot(a: list[float], b: list[float]) -> float:
    total = 0.0
    for x, y in zip(a, b):
        total += x * y
    return total


def _magnitude(vector: list[float]) -> float:
    total = 0.0
    for value in vector:
        total += value * value
    return math.sqrt(total)


class PythonSequentialEngine(BaseRecommendationEngine):
    name = "python"

    def recommend(
        self,
        query_embedding: Any,
        candidates: Iterable[Candidate | Mapping[str, Any]],
        *,
        top_k: int | None = None,
        config: EngineConfig | None = None,
        query_id: str | None = None,
    ) -> EngineResult:
        started = time.perf_counter()
        cfg = validate_config(config, top_k)
        prepared = prepare_input(
            query_embedding,
            candidates,
            query_id=query_id,
            exclude_ids=cfg.exclude_ids,
        )

        scored: list[tuple[str, float, dict[str, Any]]] = []

        if cfg.top_k > 0 and prepared.ids:
            query_norm = (
                _magnitude(prepared.query) if cfg.metric == "cosine" else 0.0
            )
            for item_id, embedding, metadata in zip(
                prepared.ids, prepared.embeddings, prepared.metadata
            ):
                dot = _dot(prepared.query, embedding)
                if cfg.metric == "cosine":
                    candidate_norm = _magnitude(embedding)
                    if query_norm == 0.0 or candidate_norm == 0.0:
                        # Cosine similarity with a zero vector is undefined;
                        # we define it as 0.0 (no affinity) for determinism.
                        score = 0.0
                    else:
                        score = dot / (query_norm * candidate_norm)
                else:
                    score = dot

                if cfg.min_score is not None and score < cfg.min_score:
                    continue
                scored.append((item_id, score, metadata))

        recommendations: list[Recommendation] = rank_scored(scored, cfg.top_k)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return EngineResult(
            query_id=query_id,
            backend=self.name,
            recommendations=recommendations,
            dimension=prepared.dimension,
            num_candidates=len(prepared.ids),
            elapsed_ms=elapsed_ms,
        )
