"""Medical report schemas."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class ExtractedParameterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    test_name: str
    value: str | None = None
    unit: str | None = None
    reference_range: str | None = None
    parameter_date: date | None = None
    confidence: float | None = None
    needs_review: bool


class MedicalReportSummary(BaseModel):
    id: int
    filename: str
    mime_type: str
    file_size: int
    status: str
    ocr_used: bool
    error_message: str | None = None
    uploaded_at: datetime
    processed_at: datetime | None = None
    parameter_count: int = 0


class MedicalReportRead(MedicalReportSummary):
    raw_text: str | None = None
    parameters: list[ExtractedParameterRead] = Field(default_factory=list)
    safety_note: str = (
        "Extracted values are automated suggestions and may be incomplete or "
        "incorrect. Confirm them with a clinician; this is not a diagnosis."
    )


class ReportListResponse(BaseModel):
    count: int
    items: list[MedicalReportSummary]
