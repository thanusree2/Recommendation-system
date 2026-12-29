"""Unified history schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

HistoryEventType = Literal[
    "assessment", "recommendation", "report", "appointment", "tracker"
]


class HistoryEventRead(BaseModel):
    event_type: HistoryEventType
    reference_id: int
    title: str
    detail: str | None = None
    occurred_at: datetime


class HistoryResponse(BaseModel):
    count: int
    items: list[HistoryEventRead] = Field(default_factory=list)
