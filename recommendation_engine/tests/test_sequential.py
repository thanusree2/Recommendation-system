"""Pure-Python reference backend correctness tests."""

from __future__ import annotations

import pytest

from recommendation_engine import Candidate, EngineConfig, get_engine


@pytest.fixture()
def engine():
    return get_engine("python")


def test_known_cosine_scores(engine) -> None:
    candidates = [
        Candidate("same", [1.0, 0.0]),      # cos = 1
        Candidate("orthogonal", [0.0, 1.0]),  # cos = 0
        Candidate("opposite", [-1.0, 0.0]),   # cos = -1
        Candidate("diagonal", [1.0, 1.0]),    # cos = 1/sqrt(2)
    ]
    result = engine.recommend([1.0, 0.0], candidates, top_k=4)
    scores = {rec.item_id: rec.score for rec in result.recommendations}

    assert scores["same"] == pytest.approx(1.0)
    assert scores["orthogonal"] == pytest.approx(0.0)
    assert scores["opposite"] == pytest.approx(-1.0)
    assert scores["diagonal"] == pytest.approx(0.7071067811865476)
    assert [rec.item_id for rec in result.recommendations] == [
        "same",
        "diagonal",
        "orthogonal",
        "opposite",
    ]


def test_dot_product_metric(engine) -> None:
    candidates = [Candidate("a", [1.0, 1.0]), Candidate("b", [2.0, 0.0])]
    result = engine.recommend(
        [1.0, 1.0],
        candidates,
        top_k=2,
        config=EngineConfig(metric="dot"),
    )
    scores = {rec.item_id: rec.score for rec in result.recommendations}
    assert scores["a"] == pytest.approx(2.0)
    assert scores["b"] == pytest.approx(2.0)
    # Equal scores -> tie-break by id ascending.
    assert [rec.item_id for rec in result.recommendations] == ["a", "b"]


def test_metadata_is_preserved(engine) -> None:
    candidates = [Candidate("a", [1.0, 0.0], metadata={"title": "Alpha"})]
    result = engine.recommend([1.0, 0.0], candidates, top_k=1)
    assert result.recommendations[0].metadata == {"title": "Alpha"}


def test_result_reports_dimension_and_counts(engine) -> None:
    candidates = [Candidate(f"i{i}", [1.0, 0.0, 0.0]) for i in range(3)]
    result = engine.recommend([1.0, 0.0, 0.0], candidates, top_k=2)
    assert result.dimension == 3
    assert result.num_candidates == 3
    assert result.backend == "python"
    assert len(result.recommendations) == 2
