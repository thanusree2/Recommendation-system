"""Patient profile schemas."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class ProfileUpdate(BaseModel):
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, max_length=32)
    location: str | None = Field(default=None, max_length=255)
    preferred_language: str | None = Field(default=None, max_length=16)
    medical_history: str | None = None
    conditions: str | None = None
    allergies: str | None = None
    medications: str | None = None
    diet_preferences: str | None = None
    lifestyle_preferences: str | None = None
    consent_settings: dict | None = None


class ProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    date_of_birth: date | None = None
    gender: str | None = None
    location: str | None = None
    preferred_language: str
    medical_history: str | None = None
    conditions: str | None = None
    allergies: str | None = None
    medications: str | None = None
    diet_preferences: str | None = None
    lifestyle_preferences: str | None = None
    consent_settings: dict = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
