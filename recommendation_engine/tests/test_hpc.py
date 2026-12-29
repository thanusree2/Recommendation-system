"""OpenMP / SIMD backend tests: parity across modes and thread counts."""

from __future__ import annotations

import pytest

from recommendation_engine import available_backends, get_engine
from recommendation_engine.backends.cpp_backend import (
    CppOpenMPEngine,
    CppOpenMPSIMDEngine,
    CppSequentialEngine,
    CppSIMDEngine,
)


def _assert_same(reference, other, tolerance: float = 1e-9) -> None:
    assert [r.item_id for r in other.recommendations] == [
        r.item_id for r in reference.recommendations
    ]
    for a, b in zip(other.recommendations, reference.recommendations):
        assert a.score == pytest.approx(b.score, abs=tolerance)


def test_registry_exposes_hpc_backends() -> None:
    backends = set(available_backends())
    assert {"cpp", "cpp_omp", "cpp_simd", "cpp_omp_simd"} <= backends


@pytest.mark.parametrize(
    "engine_factory",
    [
        lambda: CppSequentialEngine(),
        lambda: CppSIMDEngine(),
        lambda: CppOpenMPEngine(threads=4),
        lambda: CppOpenMPSIMDEngine(threads=4),
    ],
)
def test_modes_match_numpy(engine_factory, cpp_engine, dataset) -> None:
    query, candidates, _ = dataset
    expected = get_engine("numpy").recommend(query, candidates, top_k=10)
    actual = engine_factory().recommend(query, candidates, top_k=10)
    _assert_same(expected, actual)


def test_thread_count_does_not_change_results(cpp_engine, dataset) -> None:
    query, candidates, _ = dataset
    reference = CppSequentialEngine().recommend(query, candidates, top_k=10)
    for threads in (1, 2, 4):
        result = CppOpenMPEngine(threads=threads).recommend(
            query, candidates, top_k=10
        )
        _assert_same(reference, result)


def test_diagnostics_report_compute_time_and_threads(cpp_engine, dataset) -> None:
    query, candidates, _ = dataset
    result = CppOpenMPEngine(threads=2, repeat=2).recommend(
        query, candidates, top_k=5
    )
    assert "compute_ms" in result.diagnostics
    assert result.diagnostics["compute_ms"] >= 0.0
    assert result.diagnostics["threads"] == 2
    assert result.diagnostics["mode"] == 1


def test_simd_mode_reports_mode_2(cpp_engine, dataset) -> None:
    query, candidates, _ = dataset
    result = CppSIMDEngine().recommend(query, candidates, top_k=3)
    assert result.diagnostics.get("mode") == 2
    assert result.diagnostics.get("threads") == 1
