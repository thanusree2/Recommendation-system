"""Thin application wrapper around the standalone recommendation engine.

The backend knows only about the public engine API.  It does not contain any
similarity math.  If the requested native backend is unavailable we fall back
to NumPy and report the *actual* backend that ran (never falsely claim GPU or
native execution).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from recommendation_engine import EngineConfig, EngineResult, available_backends, get_engine
from recommendation_engine.core.exceptions import EngineError

from app.core.logging import get_logger

logger = get_logger(__name__)


class EngineService:
    def available_backends(self) -> list[str]:
        return available_backends()

    def run(
        self,
        *,
        query_embedding: list[float],
        candidates: list[Any],
        top_k: int,
        backend: str,
        metric: str = "cosine",
        query_id: str | None = None,
    ) -> tuple[EngineResult, bool]:
        """Return ``(result, fallback_used)``."""
        config = EngineConfig(metric=metric, top_k=top_k)
        try:
            engine = get_engine(backend)
            result = engine.recommend(
                query_embedding, candidates, top_k=top_k, config=config, query_id=query_id
            )
            return result, False
        except EngineError as exc:
            if backend == "numpy":
                raise
            logger.warning("Backend %s unavailable (%s); falling back to numpy", backend, exc)
            config = replace(config, top_k=top_k)
            engine = get_engine("numpy")
            result = engine.recommend(
                query_embedding, candidates, top_k=top_k, config=config, query_id=query_id
            )
            return result, True
