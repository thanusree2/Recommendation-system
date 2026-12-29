"""Cross-backend contract tests: every CPU backend must agree."""

from __future__ import annotations

import pytest

from recommendation_engine import EngineConfig, get_engine


def _assert_agree(reference, other, tolerance: float = 1e-9) -> None:
    ref_recs = reference.recommendations
    other_recs = other.recommendations
    assert [r.item_id for r in other_recs] == [r.item_id for r in ref_recs]
    for a, b in zip(other_recs, ref_recs):
        assert a.score == pytest.approx(b.score, abs=tolerance)


@pytest.mark.parametrize("metric", ["cosine", "dot"])
def test_all_backends_agree(cpp_engine, dataset, metric: str) -> None:
    query, candidates, _ = dataset
    config = EngineConfig(metric=metric, batch_size=7)
    python_result = get_engine("python").recommend(
        query, candidates, top_k=12, config=config
    )
    numpy_result = get_engine("numpy").recommend(
        query, candidates, top_k=12, config=config
    )
    cpp_result = cpp_engine.recommend(query, candidates, top_k=12, config=config)

    _assert_agree(python_result, numpy_result)
    _assert_agree(python_result, cpp_result)


def test_self_exclusion_consistent(cpp_engine, dataset) -> None:
    query, candidates, ids = dataset
    query_id = ids[0]
    for engine in (get_engine("python"), get_engine("numpy"), cpp_engine):
        result = engine.recommend(query, candidates, top_k=5, query_id=query_id)
        assert query_id not in [rec.item_id for rec in result.recommendations]
