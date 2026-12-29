"""Ingestion request/response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class IngestionRequest(BaseModel):
    source: str = Field(min_length=1, max_length=64)
    embed: bool = True


class IngestionReport(BaseModel):
    source: str
    seen: int
    created: int
    skipped: int
    errors: list[str]
    embedding_model: str | None = None


class IngestionSourceInfo(BaseModel):
    name: str
    source_type: str
    base_url: str | None = None
    license: str | None = None
    attribution: str | None = None
    notes: str | None = None


class IngestionSourcesResponse(BaseModel):
    sources: list[IngestionSourceInfo]


class DemoSeedResponse(BaseModel):
    created_resources: int
    created_affiliations: int
    total_resources: int
    total_affiliations: int
