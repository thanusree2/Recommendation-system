"""NumPy vectorized backend.

Core idea
---------
For a normalized candidate matrix ``X`` (shape ``n x d``, each row a unit
vector) and a normalized query vector ``q`` (shape ``d``), the matrix-vector
product

    S = X @ q

produces **all n cosine similarities at once**.  NumPy dispatches this to an
optimized BLAS kernel instead of a Python loop.

Memory optimization
-------------------
We deliberately do **not** build the full ``n x n`` similarity matrix (which is
what ``X @ X.T`` would do).  Instead we process candidates in batches of
``batch_size`` rows and keep only a running pool of the best ``top_k`` results.
Peak score memory is therefore ``O(batch_size)``, not ``O(n)`` (and never
``O(n^2)``).
"""

from __future__ import annotations

import time
from collections.abc import Iterable, Mapping
from typing import Any

import numpy as np

from recommendation_engine.core.similarity import (
    l2_normalize_rows,
    l2_normalize_vector,
    to_matrix,
    top_k_indices,
)
from recommendation_engine.core.types import (
    Candidate,
    EngineConfig,
    EngineResult,
    Recommendation,
)
from recommendation_engine.core.validation import prepare_input, validate_config
from recommendation_engine.interfaces.engine import BaseRecommendationEngine


class NumPyEngine(BaseRecommendationEngine):
    name = "numpy"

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

        num_candidates = len(prepared.ids)
        if num_candidates == 0 or cfg.top_k == 0:
            return self._empty_result(started, cfg, prepared.dimension, num_candidates, query_id)

        matrix = to_matrix(prepared.embeddings)  # (n, d) contiguous
        query = np.asarray(prepared.query, dtype=np.float64)

        if cfg.metric == "cosine":
            matrix = l2_normalize_rows(matrix)
            query = l2_normalize_vector(query)
        # For "dot", raw vectors are used directly.

        ids = np.asarray(prepared.ids)
        batch_size = min(cfg.batch_size, num_candidates)
        pool: list[tuple[float, int]] = []

        for start in range(0, num_candidates, batch_size):
            end = min(start + batch_size, num_candidates)
            scores = matrix[start:end] @ query  # one BLAS call per batch

            if cfg.min_score is not None:
                # Mark below-threshold rows with -inf; they are filtered below.
                scores = np.where(scores >= cfg.min_score, scores, -np.inf)

            k = min(cfg.top_k, end - start)
            best_local = top_k_indices(scores, ids[start:end], k)
            for local_index in best_local:
                score = float(scores[local_index])
                if np.isfinite(score):
                    pool.append((score, start + int(local_index)))

        # Merge per-batch winners and apply the global deterministic ordering.
        pool.sort(key=lambda entry: (-entry[0], prepared.ids[entry[1]]))
        recommendations = [
            Recommendation(
                item_id=prepared.ids[index],
                score=score,
                metadata=prepared.metadata[index],
            )
            for score, index in pool[: cfg.top_k]
        ]

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return EngineResult(
            query_id=query_id,
            backend=self.name,
            recommendations=recommendations,
            dimension=prepared.dimension,
            num_candidates=num_candidates,
            elapsed_ms=elapsed_ms,
        )

    def _empty_result(
        self,
        started: float,
        cfg: EngineConfig,
        dimension: int,
        num_candidates: int,
        query_id: str | None,
    ) -> EngineResult:
        return EngineResult(
            query_id=query_id,
            backend=self.name,
            recommendations=[],
            dimension=dimension,
            num_candidates=num_candidates,
            elapsed_ms=(time.perf_counter() - started) * 1000.0,
        )
