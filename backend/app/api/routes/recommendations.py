"""Recommendation endpoint (engine integration)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.exceptions import ValidationError
from app.schemas.recommendation import (
    RecommendationCompareRequest,
    RecommendationCompareResponse,
    RecommendationRequest,
    RecommendationResponse,
)
from app.services.resource_service import ResourceService
from recommendation_engine import available_backends

router = APIRouter(prefix="/recommendations", tags=["recommendations"])
settings = get_settings()


@router.post("", response_model=RecommendationResponse)
def create_recommendation(
    payload: RecommendationRequest, user: CurrentUser, db: DbSession
) -> RecommendationResponse:
    backend = payload.backend or settings.engine_default_backend
    if backend not in available_backends():
        raise ValidationError(
            f"Unknown engine backend {backend!r}. "
            f"Available: {', '.join(available_backends())}"
        )
    result = ResourceService(db).recommend(
        user_id=user.id,
        query_text=payload.query_text,
        resource_type=payload.resource_type,
        top_k=payload.top_k,
        backend=backend,
        metric=payload.metric,
    )
    return RecommendationResponse(**result)


@router.post("/compare", response_model=RecommendationCompareResponse)
def compare_recommendations(
    payload: RecommendationCompareRequest, user: CurrentUser, db: DbSession
) -> RecommendationCompareResponse:
    """CPU vs GPU ranking over the real catalog for comparison clients.

    The GPU side is ``null`` with an explanatory message when CUDA is not
    available; no GPU timing is fabricated.
    """
    result = ResourceService(db).compare(
        query_text=payload.query_text,
        resource_type=payload.resource_type,
        top_k=payload.top_k,
        metric=payload.metric,
    )
    return RecommendationCompareResponse(**result)
