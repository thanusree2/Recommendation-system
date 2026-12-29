"""NumPy vectorized backend tests (correctness + batching)."""

from __future__ import annotations

import pytest

from recommendation_engine import Candidate, EngineConfig, get_engine


@pytest.fixture()
def engine():
    return get_engine("numpy")


def _ids_scores(result):
    return [(rec.item_id, rec.score) for rec in result.recommendations]


def test_matches_sequential_cosine(engine, dataset) -> None:
    query, candidates, _ = dataset
    expected = get_engine("python").recommend(query, candidates, top_k=10)
    actual = engine.recommend(query, candidates, top_k=10)

    assert [r.item_id for r in actual.recommendations] == [
        r.item_id for r in expected.recommendations
    ]
    for a, e in zip(actual.recommendations, expected.recommendations):
        assert a.score == pytest.approx(e.score, abs=1e-9)


def test_matches_sequential_dot(engine, dataset) -> None:
    query, candidates, _ = dataset
    cfg = EngineConfig(metric="dot")
    expected = get_engine("python").recommend(query, candidates, top_k=10, config=cfg)
    actual = engine.recommend(query, candidates, top_k=10, config=cfg)

    assert [r.item_id for r in actual.recommendations] == [
        r.item_id for r in expected.recommendations
    ]
    for a, e in zip(actual.recommendations, expected.recommendations):
        assert a.score == pytest.approx(e.score, abs=1e-9)


def test_batching_does_not_change_results(engine, dataset) -> None:
    query, candidates, _ = dataset
    one_batch = engine.recommend(
        query, candidates, top_k=8, config=EngineConfig(batch_size=1000)
    )
    many_batches = engine.recommend(
        query, candidates, top_k=8, config=EngineConfig(batch_size=3)
    )
    a = _ids_scores(one_batch)
    b = _ids_scores(many_batches)
    assert [item_id for item_id, _ in a] == [item_id for item_id, _ in b]
    for (_, score_a), (_, score_b) in zip(a, b):
        assert score_a == pytest.approx(score_b, abs=1e-12)


def test_zero_vector_rows_are_handled(engine) -> None:
    candidates = [
        Candidate("zero", [0.0, 0.0, 0.0]),
        Candidate("good", [1.0, 0.0, 0.0]),
    ]
    result = engine.recommend([1.0, 0.0, 0.0], candidates, top_k=2)
    scores = {rec.item_id: rec.score for rec in result.recommendations}
    assert scores["zero"] == 0.0
    assert scores["good"] == pytest.approx(1.0)


def test_min_score_applies_across_batches(engine, dataset) -> None:
    query, candidates, _ = dataset
    result = engine.recommend(
        query,
        candidates,
        top_k=100,
        config=EngineConfig(batch_size=5, min_score=0.0),
    )
    assert all(rec.score >= 0.0 for rec in result.recommendations)


def test_ties_are_deterministic(engine) -> None:
    candidates = [
        Candidate("b", [1.0, 0.0]),
        Candidate("a", [2.0, 0.0]),
        Candidate("c", [3.0, 0.0]),
    ]
    result = engine.recommend([1.0, 0.0], candidates, top_k=3)
    assert [rec.item_id for rec in result.recommendations] == ["a", "b", "c"]
