"""Shared deterministic datasets for engine tests."""

from __future__ import annotations

import numpy as np

from recommendation_engine import Candidate


def make_dataset(
    n: int = 40, dim: int = 6, seed: int = 7
) -> tuple[list[float], list[Candidate], list[str]]:
    """Return ``(query, candidates, ids)`` with reproducible random values."""
    rng = np.random.default_rng(seed)
    ids = [f"item_{i:03d}" for i in range(n)]
    embeddings = rng.normal(size=(n, dim))
    candidates = [
        Candidate(item_id=item_id, embedding=embeddings[i].tolist(), metadata={"i": i})
        for i, item_id in enumerate(ids)
    ]
    query = rng.normal(size=dim).tolist()
    return query, candidates, ids
