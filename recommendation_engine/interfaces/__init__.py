"""Engine interfaces and registry."""

from recommendation_engine.interfaces.engine import (
    BaseRecommendationEngine,
    available_backends,
    get_engine,
    register_engine,
)

__all__ = [
    "BaseRecommendationEngine",
    "available_backends",
    "get_engine",
    "register_engine",
]
