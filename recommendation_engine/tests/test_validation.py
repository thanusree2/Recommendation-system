"""Validation and edge-case tests (backend-independent)."""

from __future__ import annotations

import pytest

from recommendation_engine import Candidate, EngineConfig, get_engine
from recommendation_engine.core.exceptions import (
    DimensionMismatchError,
    DuplicateCandidateError,
    InvalidEmbeddingError,
    ValidationError,
)


@pytest.fixture()
def engine():
    return get_engine("python")


def test_empty_candidates_returns_empty_result(engine) -> None:
    result = engine.recommend([1.0, 0.0], [], top_k=5)
    assert result.recommendations == []
    assert result.num_candidates == 0
    assert result.dimension == 2


def test_dimension_mismatch_raises(engine) -> None:
    with pytest.raises(DimensionMismatchError):
        engine.recommend(
            [1.0, 0.0],
            [Candidate("a", [1.0, 0.0, 0.0])],
            top_k=1,
        )


def test_duplicate_ids_raise(engine) -> None:
    with pytest.raises(DuplicateCandidateError):
        engine.recommend(
            [1.0, 0.0],
            [Candidate("a", [1.0, 0.0]), Candidate("a", [0.0, 1.0])],
            top_k=1,
        )


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_embedding_raises(engine, bad_value: float) -> None:
    with pytest.raises(InvalidEmbeddingError):
        engine.recommend([1.0, bad_value], [Candidate("a", [1.0, 0.0])], top_k=1)


def test_non_numeric_embedding_raises(engine) -> None:
    with pytest.raises(InvalidEmbeddingError):
        engine.recommend(["not-a-number", 1.0], [Candidate("a", [1.0, 0.0])], top_k=1)


def test_empty_query_raises(engine) -> None:
    with pytest.raises(InvalidEmbeddingError):
        engine.recommend([], [Candidate("a", [])], top_k=1)


def test_zero_query_vector_scores_zero(engine) -> None:
    result = engine.recommend(
        [0.0, 0.0],
        [Candidate("a", [1.0, 2.0]), Candidate("b", [3.0, 4.0])],
        top_k=2,
    )
    assert len(result.recommendations) == 2
    assert all(rec.score == 0.0 for rec in result.recommendations)


def test_zero_candidate_vector_scores_zero(engine) -> None:
    result = engine.recommend(
        [1.0, 0.0],
        [Candidate("zero", [0.0, 0.0]), Candidate("x", [1.0, 0.0])],
        top_k=2,
    )
    by_id = {rec.item_id: rec.score for rec in result.recommendations}
    assert by_id["zero"] == 0.0
    assert by_id["x"] == pytest.approx(1.0)


def test_top_k_larger_than_candidates_returns_all(engine) -> None:
    result = engine.recommend(
        [1.0, 0.0],
        [Candidate("a", [1.0, 0.0]), Candidate("b", [0.0, 1.0])],
        top_k=10,
    )
    assert len(result.recommendations) == 2


def test_top_k_zero_returns_empty(engine) -> None:
    result = engine.recommend(
        [1.0, 0.0], [Candidate("a", [1.0, 0.0])], top_k=0
    )
    assert result.recommendations == []


def test_negative_top_k_raises(engine) -> None:
    with pytest.raises(ValidationError):
        engine.recommend([1.0, 0.0], [Candidate("a", [1.0, 0.0])], top_k=-1)


def test_self_recommendation_excluded_by_query_id(engine) -> None:
    candidates = [
        Candidate("user_1", [1.0, 0.0]),
        Candidate("item_1", [1.0, 0.0]),
    ]
    result = engine.recommend(
        [1.0, 0.0], candidates, top_k=2, query_id="user_1"
    )
    assert [rec.item_id for rec in result.recommendations] == ["item_1"]


def test_exclude_ids_config(engine) -> None:
    candidates = [Candidate("a", [1.0, 0.0]), Candidate("b", [1.0, 0.0])]
    result = engine.recommend(
        [1.0, 0.0],
        candidates,
        top_k=2,
        config=EngineConfig(exclude_ids=frozenset({"a"})),
    )
    assert [rec.item_id for rec in result.recommendations] == ["b"]


def test_ties_break_by_item_id_ascending(engine) -> None:
    candidates = [
        Candidate("b", [1.0, 0.0]),
        Candidate("a", [2.0, 0.0]),
        Candidate("c", [0.0, 1.0]),
    ]
    result = engine.recommend([1.0, 0.0], candidates, top_k=2)
    assert [rec.item_id for rec in result.recommendations] == ["a", "b"]


def test_min_score_filters(engine) -> None:
    candidates = [Candidate("a", [1.0, 0.0]), Candidate("b", [0.0, 1.0])]
    result = engine.recommend(
        [1.0, 0.0],
        candidates,
        top_k=5,
        config=EngineConfig(min_score=0.5),
    )
    assert [rec.item_id for rec in result.recommendations] == ["a"]


def test_mapping_candidates_supported(engine) -> None:
    result = engine.recommend(
        [1.0, 0.0],
        [{"item_id": "a", "embedding": [1.0, 0.0], "metadata": {"k": "v"}}],
        top_k=1,
    )
    assert result.recommendations[0].item_id == "a"
    assert result.recommendations[0].metadata == {"k": "v"}
