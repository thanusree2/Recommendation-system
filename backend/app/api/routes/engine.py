"""Engine diagnostics, direct ranking, and CPU-vs-GPU comparison endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.core.exceptions import ValidationError
from app.schemas.engine import (
    EngineBackendsResponse,
    EngineCompareRequest,
    EngineCompareResponse,
    EnginePerformanceResponse,
    EngineRecommendRequest,
    EngineRecommendationOut,
    EngineResultResponse,
)
from app.services.engine_service import EngineService
from app.services.performance_service import PerformanceService
from recommendation_engine import Candidate, EngineConfig, available_backends, get_engine
from recommendation_engine.core.exceptions import EngineError

router = APIRouter(prefix="/engine", tags=["engine"])
settings = get_settings()


def _result_response(
    result, *, requested_backend: str, fallback_used: bool
) -> EngineResultResponse:
    return EngineResultResponse(
        query_id=result.query_id,
        backend=result.backend,
        requested_backend=requested_backend,
        fallback_used=fallback_used,
        dimension=result.dimension,
        num_candidates=result.num_candidates,
        elapsed_ms=result.elapsed_ms,
        diagnostics=result.diagnostics,
        recommendations=[
            EngineRecommendationOut(
                item_id=rec.item_id, score=rec.score, metadata=rec.metadata
            )
            for rec in result.recommendations
        ],
    )


def _candidates(payload: EngineRecommendRequest | EngineCompareRequest):
    return [
        Candidate(
            item_id=item.item_id,
            embedding=item.embedding,
            metadata=item.metadata,
        )
        for item in payload.candidates
    ]


@router.get("/backends", response_model=EngineBackendsResponse)
def list_backends() -> EngineBackendsResponse:
    return EngineBackendsResponse(
        available=available_backends(), default=settings.engine_default_backend
    )


@router.get("/performance", response_model=EnginePerformanceResponse)
def engine_performance() -> EnginePerformanceResponse:
    """Latest CPU/GPU benchmark rows for the recommendation/performance UI."""
    return EnginePerformanceResponse(**PerformanceService().latest())


@router.post("/recommend", response_model=EngineResultResponse)
def run_engine(payload: EngineRecommendRequest, user: CurrentUser) -> EngineResultResponse:
    backend = payload.backend or settings.engine_default_backend
    if backend not in available_backends():
        raise ValidationError(
            f"Unknown engine backend {backend!r}. "
            f"Available: {', '.join(available_backends())}"
        )

    try:
        result, fallback = EngineService().run(
            query_embedding=payload.query_embedding,
            candidates=_candidates(payload),
            top_k=payload.top_k,
            backend=backend,
            metric=payload.metric,
        )
    except EngineError as exc:
        raise ValidationError(str(exc)) from exc

    return _result_response(
        result, requested_backend=backend, fallback_used=fallback
    )


@router.post("/compare", response_model=EngineCompareResponse)
def compare_engine(
    payload: EngineCompareRequest, user: CurrentUser
) -> EngineCompareResponse:
    """Run the same ranking on CPU and CUDA, if CUDA is available.

    This is the data source for CPU vs GPU comparison clients that show latency
    and top-k agreement.  On a CPU-only machine the GPU field is null
    and the reason is returned; no GPU timing is fabricated.
    """
    candidates = _candidates(payload)
    config = EngineConfig(metric=payload.metric, top_k=payload.top_k)
    try:
        cpu_result = get_engine("numpy").recommend(
            payload.query_embedding,
            candidates,
            top_k=payload.top_k,
            config=config,
        )
    except EngineError as exc:
        raise ValidationError(str(exc)) from exc

    cpu = _result_response(
        cpu_result, requested_backend="numpy", fallback_used=False
    )
    cpu_ids = [item.item_id for item in cpu_result.recommendations]

    try:
        gpu_result = get_engine("cuda").recommend(
            payload.query_embedding,
            candidates,
            top_k=payload.top_k,
            config=config,
        )
    except EngineError as exc:
        return EngineCompareResponse(
            cpu=cpu,
            gpu=None,
            gpu_available=False,
            message=str(exc),
        )

    gpu = _result_response(
        gpu_result, requested_backend="cuda", fallback_used=False
    )
    gpu_ids = [item.item_id for item in gpu_result.recommendations]
    return EngineCompareResponse(
        cpu=cpu,
        gpu=gpu,
        gpu_available=True,
        topk_match=gpu_ids == cpu_ids,
        message="CUDA executed on the target GPU.",
    )
