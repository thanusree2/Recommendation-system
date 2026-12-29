"""Core data types shared by every backend.

The contract is deliberately simple and numerical:

* an input ``query_embedding`` (list/sequence of floats)
* a list of ``Candidate`` objects (item id + embedding + optional metadata)
* an ``EngineConfig`` (top_k, metric, batching, exclusions)
* an ``EngineResult`` (ranked recommendations + timing + metadata)

Every backend returns the same ``EngineResult`` shape, so application logic
never changes when switching from Python to NumPy to C++.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

_VALID_METRICS = {"cosine", "dot"}


@dataclass(frozen=True)
class Candidate:
    """A single item that can be recommended."""

    item_id: str
    embedding: Sequence[float]
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.item_id, str) or not self.item_id:
            raise ValueError("Candidate.item_id must be a non-empty string")


@dataclass
class EngineConfig:
    """Configuration for a recommendation call."""

    top_k: int = 5
    batch_size: int = 1024
    metric: str = "cosine"  # "cosine" | "dot"
    exclude_ids: frozenset[str] = frozenset()
    min_score: float | None = None

    def __post_init__(self) -> None:
        if self.metric not in _VALID_METRICS:
            raise ValueError(f"metric must be one of {_VALID_METRICS}, got {self.metric!r}")
        if self.top_k < 0:
            raise ValueError("top_k must be >= 0")
        if self.batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if isinstance(self.exclude_ids, (set, list, tuple)):
            self.exclude_ids = frozenset(self.exclude_ids)


@dataclass(frozen=True)
class Recommendation:
    """One ranked recommendation returned to the caller."""

    item_id: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class EngineResult:
    """Uniform result returned by every backend."""

    query_id: str | None
    backend: str
    recommendations: list[Recommendation]
    dimension: int
    num_candidates: int
    elapsed_ms: float
    # Backend-specific timing/telemetry (e.g. native compute_ms, threads).
    diagnostics: dict[str, Any] = field(default_factory=dict)
