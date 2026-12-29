"""Recommendation request/response schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class RecommendationRequest(BaseModel):
    query_text: str = Field(min_length=1, max_length=2000)
    resource_type: str | None = Field(default=None, max_length=32)
    top_k: int = Field(default=5, ge=1, le=50)
    backend: str | None = Field(default=None, max_length=32)
    metric: Literal["cosine", "dot"] = "cosine"

    @field_validator("query_text")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("query_text must not be blank")
        return stripped


class RecommendationCompareRequest(BaseModel):
    query_text: str = Field(min_length=1, max_length=2000)
    resource_type: str | None = Field(default=None, max_length=32)
    top_k: int = Field(default=5, ge=1, le=50)
    metric: Literal["cosine", "dot"] = "cosine"

    @field_validator("query_text")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("query_text must not be blank")
        return stripped


class RecommendationItem(BaseModel):
    resource_id: int
    title: str
    resource_type: str
    summary: str | None = None
    specialty: str | None = None
    website: str | None = None
    booking_url: str | None = None
    source_name: str | None = None
    provenance_status: str
    language: str
    score: float
    why: str


class RecommendationResponse(BaseModel):
    query: str
    backend: str
    requested_backend: str
    fallback_used: bool
    metric: str
    count: int
    items: list[RecommendationItem]
    safety_note: str
    elapsed_ms: float
    diagnostics: dict[str, Any] = Field(default_factory=dict)


class RecommendationCompareResponse(BaseModel):
    query: str
    gpu_available: bool
    requested_gpu_backend: str = "cuda"
    topk_match: bool | None = None
    message: str | None = None
    cpu: RecommendationResponse
    gpu: RecommendationResponse | None = None
    safety_note: str
