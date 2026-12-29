"""Symptom assessment schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Urgency = Literal["low", "moderate", "high", "emergency"]


class SymptomAssessmentRequest(BaseModel):
    symptoms_text: str = Field(min_length=1, max_length=4000)
    duration: str | None = Field(default=None, max_length=128)
    severity: str | None = Field(default=None, max_length=32)
    frequency: str | None = Field(default=None, max_length=64)
    associated_symptoms: str | None = Field(default=None, max_length=2000)
    history: str | None = Field(default=None, max_length=4000)

    @field_validator("symptoms_text")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("symptoms_text must not be blank")
        return stripped


class SymptomAssessmentResponse(BaseModel):
    id: int
    symptoms_text: str
    duration: str | None = None
    severity: str | None = None
    frequency: str | None = None
    associated_symptoms: str | None = None
    history: str | None = None
    urgency: Urgency
    concerns: list[str] = Field(default_factory=list)
    recommended_specialty: str | None = None
    next_steps: list[str] = Field(default_factory=list)
    emergency_warning: str | None = None
    disclaimer: str
    created_at: datetime


class AssessmentListResponse(BaseModel):
    count: int
    items: list[SymptomAssessmentResponse]
