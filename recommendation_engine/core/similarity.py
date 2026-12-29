"""NumPy similarity helpers used by the vectorized backend.

All matrices are stored row-major and contiguous (``C`` order): each row is one
candidate embedding.  That layout is what makes ``X @ q`` a single BLAS call
and is also cache-friendly for the batch loop.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def to_matrix(embeddings: Sequence[Sequence[float]]) -> np.ndarray:
    """Stack embeddings into a contiguous float64 matrix of shape (n, dim)."""
    return np.ascontiguousarray(np.asarray(embeddings, dtype=np.float64))


def l2_normalize_vector(vector: np.ndarray) -> np.ndarray:
    """Return a unit-length copy; a zero vector stays all zeros."""
    norm = float(np.linalg.norm(vector))
    if norm == 0.0:
        return np.zeros_like(vector)
    return vector / norm


def l2_normalize_rows(matrix: np.ndarray) -> np.ndarray:
    """Normalize each row to unit length; zero rows stay all zeros.

    ``np.divide(..., where=...)`` avoids the divide-by-zero warning and, more
    importantly, avoids producing NaN for zero vectors.
    """
    norms = np.linalg.norm(matrix, axis=1)
    normalized = np.zeros_like(matrix)
    np.divide(
        matrix,
        norms[:, None],
        out=normalized,
        where=(norms > 0.0)[:, None],
    )
    return normalized


def top_k_indices(scores: np.ndarray, ids: np.ndarray, k: int) -> np.ndarray:
    """Indices of the best ``k`` scores using deterministic tie-breaking.

    ``np.lexsort`` sorts by the *last* key first, so this means:
    primary key = ``-scores`` (descending score), secondary = ``ids`` (ascending).
    """
    if k <= 0 or scores.size == 0:
        return np.empty(0, dtype=np.int64)
    order = np.lexsort((ids, -scores))
    return order[: min(k, scores.size)]
