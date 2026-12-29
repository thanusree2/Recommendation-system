"""Input validation shared by all backends.

Keeping validation in one place guarantees every backend rejects the same bad
inputs and handles edge cases (zero vectors, NaN/inf, duplicate ids,
dimension mismatch, empty candidate lists) identically.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Any

from recommendation_engine.core.exceptions import (
    DimensionMismatchError,
    DuplicateCandidateError,
    InvalidEmbeddingError,
    ValidationError,
)
from recommendation_engine.core.types import Candidate, EngineConfig


@dataclass
class PreparedInput:
    """Validated, backend-agnostic representation of a recommendation request."""

    query: list[float]
    ids: list[str]
    embeddings: list[list[float]]
    metadata: list[dict[str, Any]]
    dimension: int


def validate_embedding(values: Any, *, field_name: str = "embedding") -> list[float]:
    """Coerce an embedding to a list of finite floats.

    Raises:
        InvalidEmbeddingError: if empty, non-numeric, NaN or infinite.
    """
    if values is None:
        raise InvalidEmbeddingError(f"{field_name} is required")
    try:
        floats = [float(v) for v in values]
    except (TypeError, ValueError) as exc:
        raise InvalidEmbeddingError(
            f"{field_name} must contain only numeric values"
        ) from exc
    if not floats:
        raise InvalidEmbeddingError(f"{field_name} must not be empty")
    for index, value in enumerate(floats):
        if not math.isfinite(value):
            raise InvalidEmbeddingError(
                f"{field_name}[{index}] is {value!r}; NaN/infinite values are not allowed"
            )
    return floats


def validate_config(config: EngineConfig | None, top_k: int | None) -> EngineConfig:
    """Return a validated config, applying an explicit ``top_k`` override."""
    cfg = config or EngineConfig()
    if top_k is not None:
        if top_k < 0:
            raise ValidationError("top_k must be >= 0")
        cfg = replace(cfg, top_k=top_k)
    if cfg.top_k < 0:
        raise ValidationError("top_k must be >= 0")
    if cfg.batch_size < 1:
        raise ValidationError("batch_size must be >= 1")
    if cfg.metric not in {"cosine", "dot"}:
        raise ValidationError("metric must be 'cosine' or 'dot'")
    if cfg.min_score is not None and not math.isfinite(cfg.min_score):
        raise ValidationError("min_score must be a finite number")
    return cfg


def _coerce_candidate(raw: Candidate | Mapping[str, Any]) -> Candidate:
    if isinstance(raw, Candidate):
        return raw
    if isinstance(raw, Mapping):
        try:
            item_id = raw["item_id"]
            embedding = raw["embedding"]
        except KeyError as exc:
            raise ValidationError(
                "candidate mappings must contain 'item_id' and 'embedding'"
            ) from exc
        metadata = raw.get("metadata") or {}
        if not isinstance(metadata, dict):
            raise ValidationError("candidate metadata must be a dict")
        if not isinstance(item_id, str) or not item_id:
            raise ValidationError("candidate item_id must be a non-empty string")
        return Candidate(item_id=item_id, embedding=embedding, metadata=metadata)
    raise ValidationError(
        "candidates must be Candidate objects or mappings with 'item_id'/'embedding'"
    )


def prepare_input(
    query_embedding: Any,
    candidates: Iterable[Candidate | Mapping[str, Any]],
    *,
    query_id: str | None = None,
    exclude_ids: frozenset[str] = frozenset(),
) -> PreparedInput:
    """Validate a query and candidate list into a uniform structure.

    * Duplicate item ids are rejected.
    * Every candidate must share the query dimension.
    * ``query_id`` (self-recommendation protection) and ``exclude_ids`` are
      removed here so every backend behaves the same.
    """
    query = validate_embedding(query_embedding, field_name="query_embedding")
    dimension = len(query)

    excluded = set(exclude_ids)
    if query_id is not None:
        excluded.add(query_id)

    ids: list[str] = []
    embeddings: list[list[float]] = []
    metadata: list[dict[str, Any]] = []
    seen: set[str] = set()

    for raw in candidates:
        candidate = _coerce_candidate(raw)
        if candidate.item_id in seen:
            raise DuplicateCandidateError(
                f"Duplicate candidate item_id {candidate.item_id!r}"
            )
        seen.add(candidate.item_id)

        if candidate.item_id in excluded:
            continue

        embedding = validate_embedding(
            candidate.embedding, field_name=f"candidate[{candidate.item_id}].embedding"
        )
        if len(embedding) != dimension:
            raise DimensionMismatchError(
                f"Candidate {candidate.item_id!r} has dimension {len(embedding)} "
                f"but the query has dimension {dimension}"
            )
        ids.append(candidate.item_id)
        embeddings.append(embedding)
        metadata.append(dict(candidate.metadata))

    return PreparedInput(
        query=query,
        ids=ids,
        embeddings=embeddings,
        metadata=metadata,
        dimension=dimension,
    )
