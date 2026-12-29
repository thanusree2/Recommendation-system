"""Healthcare resource schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ResourceType = Literal[
    "hospital", "clinic", "doctor", "article", "nutrition", "fitness", "video"
]


class ResourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_type: str
    title: str
    summary: str | None = None
    body: str | None = None
    specialty: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    contact: str | None = None
    website: str | None = None
    video_url: str | None = None
    booking_url: str | None = None
    accepting_new_patients: bool | None = None
    language: str
    tags: list[str] = Field(default_factory=list)
    provenance_status: str
    source_name: str | None = None
    created_at: datetime
    updated_at: datetime


class ResourceListResponse(BaseModel):
    count: int
    items: list[ResourceRead]


class ResourceTypeCount(BaseModel):
    resource_type: str
    count: int


class ResourceTypesResponse(BaseModel):
    total: int
    counts: list[ResourceTypeCount]


def resource_to_read(resource: Any) -> ResourceRead:
    read = ResourceRead.model_validate(resource)
    source = getattr(resource, "source", None)
    return read.model_copy(update={"source_name": source.name if source else None})
