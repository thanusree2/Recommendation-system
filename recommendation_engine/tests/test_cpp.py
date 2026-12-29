"""Native C++ backend tests (compiled via the bundled toolchain)."""

from __future__ import annotations

from pathlib import Path

import pytest

from recommendation_engine import Candidate, EngineConfig, get_engine
from recommendation_engine.backends.cpp_backend import CppSequentialEngine
from recommendation_engine.core.exceptions import EngineUnavailableError


def test_matches_python_cosine(cpp_engine, dataset) -> None:
    query, candidates, _ = dataset
    expected = get_engine("python").recommend(query, candidates, top_k=10)
    actual = cpp_engine.recommend(query, candidates, top_k=10)

    assert [r.item_id for r in actual.recommendations] == [
        r.item_id for r in expected.recommendations
    ]
    for a, e in zip(actual.recommendations, expected.recommendations):
        assert a.score == pytest.approx(e.score, abs=1e-9)


def test_matches_python_dot(cpp_engine, dataset) -> None:
    query, candidates, _ = dataset
    cfg = EngineConfig(metric="dot")
    expected = get_engine("python").recommend(query, candidates, top_k=10, config=cfg)
    actual = cpp_engine.recommend(query, candidates, top_k=10, config=cfg)

    assert [r.item_id for r in actual.recommendations] == [
        r.item_id for r in expected.recommendations
    ]
    for a, e in zip(actual.recommendations, expected.recommendations):
        assert a.score == pytest.approx(e.score, abs=1e-9)


def test_zero_vectors(cpp_engine) -> None:
    candidates = [
        Candidate("zero", [0.0, 0.0]),
        Candidate("good", [1.0, 0.0]),
    ]
    result = cpp_engine.recommend([1.0, 0.0], candidates, top_k=2)
    scores = {rec.item_id: rec.score for rec in result.recommendations}
    assert scores["zero"] == 0.0
    assert scores["good"] == pytest.approx(1.0)


def test_metadata_preserved(cpp_engine) -> None:
    candidates = [Candidate("a", [1.0, 0.0], metadata={"title": "Alpha"})]
    result = cpp_engine.recommend([1.0, 0.0], candidates, top_k=1)
    assert result.recommendations[0].metadata == {"title": "Alpha"}


def test_min_score(cpp_engine) -> None:
    candidates = [Candidate("a", [1.0, 0.0]), Candidate("b", [0.0, 1.0])]
    result = cpp_engine.recommend(
        [1.0, 0.0],
        candidates,
        top_k=5,
        config=EngineConfig(min_score=0.5),
    )
    assert [rec.item_id for rec in result.recommendations] == ["a"]


def test_empty_candidates(cpp_engine) -> None:
    result = cpp_engine.recommend([1.0, 0.0], [], top_k=5)
    assert result.recommendations == []
    assert result.num_candidates == 0


def test_top_k_larger_than_n(cpp_engine) -> None:
    candidates = [Candidate("a", [1.0, 0.0]), Candidate("b", [0.0, 1.0])]
    result = cpp_engine.recommend([1.0, 0.0], candidates, top_k=10)
    assert len(result.recommendations) == 2


def test_ties(cpp_engine) -> None:
    candidates = [
        Candidate("b", [1.0, 0.0]),
        Candidate("a", [2.0, 0.0]),
    ]
    result = cpp_engine.recommend([1.0, 0.0], candidates, top_k=2)
    assert [rec.item_id for rec in result.recommendations] == ["a", "b"]


def test_unavailable_binary_raises(tmp_path: Path) -> None:
    engine = CppSequentialEngine(
        binary_path=tmp_path / "does_not_exist.exe", auto_build=False
    )
    with pytest.raises(EngineUnavailableError):
        engine.recommend([1.0, 0.0], [Candidate("a", [1.0, 0.0])], top_k=1)
