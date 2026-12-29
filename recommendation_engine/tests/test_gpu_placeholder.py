"""GPU placeholder must be honest about unavailability."""

from __future__ import annotations

import pytest

from recommendation_engine import Candidate, available_backends, get_engine
from recommendation_engine.core.exceptions import EngineUnavailableError


def test_cuda_is_registered() -> None:
    assert "cuda" in available_backends()


def test_cuda_never_fakes_execution() -> None:
    with pytest.raises(EngineUnavailableError):
        get_engine("cuda").recommend(
            [1.0, 0.0],
            [Candidate("a", [1.0, 0.0])],
            top_k=1,
        )
