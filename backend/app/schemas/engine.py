"""Engine demo / diagnostics schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class EngineBackendsResponse(BaseModel):
    available: list[str]
    default: str


class EngineCandidate(BaseModel):
    item_id: str = Field(min_length=1)
    embedding: list[float] = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class EngineRecommendRequest(BaseModel):
    query_embedding: list[float] = Field(min_length=1)
    candidates: list[EngineCandidate] = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=100)
    backend: str | None = Field(default=None, max_length=32)
    metric: Literal["cosine", "dot"] = "cosine"


class EngineCompareRequest(BaseModel):
    query_embedding: list[float] = Field(min_length=1)
    candidates: list[EngineCandidate] = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=100)
    metric: Literal["cosine", "dot"] = "cosine"


class EngineRecommendationOut(BaseModel):
    item_id: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class EngineResultResponse(BaseModel):
    query_id: str | None = None
    backend: str
    requested_backend: str
    fallback_used: bool
    dimension: int
    num_candidates: int
    elapsed_ms: float
    diagnostics: dict[str, Any] = Field(default_factory=dict)
    recommendations: list[EngineRecommendationOut]


class EngineCompareResponse(BaseModel):
    cpu: EngineResultResponse
    gpu: EngineResultResponse | None = None
    gpu_available: bool
    requested_gpu_backend: str = "cuda"
    topk_match: bool | None = None
    message: str | None = None


class BenchmarkRow(BaseModel):
    device: str
    dtype: str
    n: int | None = None
    dim: int | None = None
    top_k: int | None = None
    h2d_ms: float | None = None
    score_ms: float | None = None
    topk_ms: float | None = None
    d2h_ms: float | None = None
    total_ms: float | None = None
    speedup_vs_cpu_f64: float | None = None
    topk_match: bool | None = None
    topk_overlap: str | None = None
    max_abs_score_diff: float | None = None
    mean_abs_score_diff: float | None = None
    notes: str | None = None


class EnginePerformanceResponse(BaseModel):
    available: bool
    gpu_available: bool = False
    generated_at: str | None = None
    dataset: dict[str, Any] = Field(default_factory=dict)
    environment: dict[str, Any] = Field(default_factory=dict)
    rows: list[BenchmarkRow] = Field(default_factory=list)
    message: str | None = None
