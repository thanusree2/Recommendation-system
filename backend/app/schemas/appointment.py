"""Appointment schemas (manual records and demo directory links)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

AppointmentStatus = Literal["planned", "completed", "cancelled"]


class AppointmentCreate(BaseModel):
    provider_name: str | None = Field(default=None, min_length=1, max_length=255)
    resource_id: int | None = Field(default=None, ge=1)
    doctor_id: int | None = Field(default=None, ge=1)
    facility_id: int | None = Field(default=None, ge=1)
    scheduled_at: datetime | None = None
    external_url: str | None = Field(default=None, max_length=512)
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _require_provider(self) -> "AppointmentCreate":
        if self.doctor_id is None and not (
            self.provider_name and self.provider_name.strip()
        ):
            raise ValueError("provider_name or doctor_id is required")
        return self


class AppointmentUpdate(BaseModel):
    provider_name: str | None = Field(default=None, min_length=1, max_length=255)
    scheduled_at: datetime | None = None
    status: AppointmentStatus | None = None
    external_url: str | None = Field(default=None, max_length=512)
    notes: str | None = Field(default=None, max_length=2000)


class AppointmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider_name: str
    resource_id: int | None = None
    doctor_id: int | None = None
    facility_id: int | None = None
    facility_name: str | None = None
    specialty: str | None = None
    scheduled_at: datetime | None = None
    status: str
    external_url: str | None = None
    booking_source: str = "manual"
    notes: str | None = None
    created_at: datetime


class AppointmentListResponse(BaseModel):
    count: int
    items: list[AppointmentRead]
