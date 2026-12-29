"""Reusable, domain-independent parallel recommendation engine.

This package has **no** dependency on FastAPI, the healthcare website,
PostgreSQL, BeautifulSoup or any specific domain.  It accepts numerical
embeddings and returns ranked items.

Public API::

    from recommendation_engine import (
        Candidate, EngineConfig, get_engine,
    )

    engine = get_engine("numpy")           # or "python", "cpp"
    result = engine.recommend(
        query_embedding=[...],
        candidates=[Candidate("item_1", [...]), ...],
        top_k=5,
        config=EngineConfig(metric="cosine"),
    )
"""

from recommendation_engine.core.types import (
    Candidate,
    EngineConfig,
    EngineResult,
    Recommendation,
)
from recommendation_engine.interfaces.engine import (
    available_backends,
    get_engine,
    register_engine,
)

__all__ = [
    "Candidate",
    "EngineConfig",
    "EngineResult",
    "Recommendation",
    "available_backends",
    "get_engine",
    "register_engine",
]

__version__ = "0.1.0"
