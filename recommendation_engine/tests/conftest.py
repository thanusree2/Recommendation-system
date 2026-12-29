"""Engine test fixtures."""

from __future__ import annotations

import pytest

from recommendation_engine import get_engine
from recommendation_engine.tests.helpers import make_dataset


@pytest.fixture(scope="session")
def cpp_engine():
    """Build the C++ backend once, or skip native tests if it cannot build."""
    from recommendation_engine.cpp.build import build_engine

    try:
        build_engine()
    except Exception as exc:  # noqa: BLE001 - any build problem => skip
        pytest.skip(f"C++ toolchain unavailable: {exc}")
    return get_engine("cpp")


@pytest.fixture()
def dataset():
    return make_dataset()
