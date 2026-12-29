"""Common engine interface + backend registry.

Every backend implements :meth:`BaseRecommendationEngine.recommend` with the
same inputs and the same ``EngineResult`` output.  The application selects a
backend by name; switching CPU implementations never changes business logic.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from typing import Any

from recommendation_engine.core.types import Candidate, EngineConfig, EngineResult


class BaseRecommendationEngine(ABC):
    """Contract implemented by Python, NumPy, C++, and future GPU backends."""

    name: str = "base"

    @abstractmethod
    def recommend(
        self,
        query_embedding: Any,
        candidates: Iterable[Candidate | Mapping[str, Any]],
        *,
        top_k: int | None = None,
        config: EngineConfig | None = None,
        query_id: str | None = None,
    ) -> EngineResult:
        """Rank ``candidates`` against ``query_embedding``.

        Args:
            query_embedding: numeric vector for the user/query.
            candidates: iterable of :class:`Candidate` or mappings with
                ``item_id``, ``embedding`` and optional ``metadata``.
            top_k: overrides ``config.top_k`` when provided.
            config: metric, batch size, exclusions, minimum score.
            query_id: if provided, the item with this id is never recommended
                (self-recommendation protection).
        """
        raise NotImplementedError


_ENGINES: dict[str, type[BaseRecommendationEngine]] = {}
_ALIASES = {"sequential": "python", "numpy_vectorized": "numpy", "c++": "cpp"}


def register_engine(name: str, engine_cls: type[BaseRecommendationEngine]) -> None:
    _ENGINES[name.lower()] = engine_cls


def _ensure_backends_loaded() -> None:
    if _ENGINES:
        return
    from recommendation_engine.backends.cpp_backend import (
        CppOpenMPEngine,
        CppOpenMPSIMDEngine,
        CppSequentialEngine,
        CppSIMDEngine,
    )
    from recommendation_engine.backends.gpu_placeholder import CudaEngine
    from recommendation_engine.backends.numpy_backend import NumPyEngine
    from recommendation_engine.backends.python_sequential import PythonSequentialEngine

    register_engine("python", PythonSequentialEngine)
    register_engine("numpy", NumPyEngine)
    register_engine("cpp", CppSequentialEngine)
    register_engine("cpp_omp", CppOpenMPEngine)
    register_engine("cpp_simd", CppSIMDEngine)
    register_engine("cpp_omp_simd", CppOpenMPSIMDEngine)
    register_engine("cuda", CudaEngine)


def available_backends() -> list[str]:
    _ensure_backends_loaded()
    return sorted(_ENGINES)


def get_engine(name: str | None = None) -> BaseRecommendationEngine:
    """Instantiate a backend by name.

    The default is ``numpy`` (reliable CPU fallback) unless
    ``RECOMMENDATION_ENGINE_BACKEND`` is set.
    """
    _ensure_backends_loaded()
    requested = name or os.environ.get("RECOMMENDATION_ENGINE_BACKEND", "numpy")
    key = _ALIASES.get(requested.lower(), requested.lower())
    if key not in _ENGINES:
        raise ValueError(
            f"Unknown engine backend {requested!r}. "
            f"Available: {', '.join(sorted(_ENGINES))}"
        )
    return _ENGINES[key]()
