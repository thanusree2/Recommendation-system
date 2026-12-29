"""Tracker schemas."""

from __future__ import annotations

import math
import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_SLUG_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class TrackerCreate(BaseModel):
    tracker_type: str = Field(min_length=1, max_length=64)
    unit: str | None = Field(default=None, max_length=32)
    target: str | None = Field(default=None, max_length=64)

    @field_validator("tracker_type")
    @classmethod
    def _normalise_type(cls, value: str) -> str:
        slug = re.sub(r"[\s-]+", "_", value.strip().lower())
        if not _SLUG_RE.match(slug):
            raise ValueError(
                "tracker_type must start with a letter and contain only "
                "letters, digits, or underscores"
            )
        return slug

    @field_validator("unit", "target")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class TrackerUpdate(BaseModel):
    unit: str | None = Field(default=None, max_length=32)
    target: str | None = Field(default=None, max_length=64)
    is_enabled: bool | None = None


class TrackerEntryCreate(BaseModel):
    value: float
    note: str | None = Field(default=None, max_length=2000)
    recorded_at: datetime | None = None

    @field_validator("value")
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be a finite number")
        return value

    @field_validator("note")
    @classmethod
    def _clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class TrackerEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tracker_id: int
    value: float
    note: str | None = None
    recorded_at: datetime
    created_at: datetime


class TrackerRead(BaseModel):
    id: int
    tracker_type: str
    unit: str | None = None
    target: str | None = None
    is_enabled: bool
    created_at: datetime
    entry_count: int = 0
    latest_value: float | None = None
    latest_recorded_at: datetime | None = None


class TrackerListResponse(BaseModel):
    count: int
    items: list[TrackerRead]


class TrackerEntryListResponse(BaseModel):
    count: int
    items: list[TrackerEntryRead]


class TrackerSummary(BaseModel):
    tracker_id: int
    tracker_type: str
    unit: str | None = None
    target: str | None = None
    count: int
    average: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    latest_value: float | None = None
    latest_recorded_at: datetime | None = None
