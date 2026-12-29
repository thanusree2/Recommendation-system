"""Demo directory schemas: doctors, facilities, affiliations, specialties."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.recommendation import RecommendationItem


class FacilitySummary(BaseModel):
    id: int
    name: str
    resource_type: str
    city: str | None = None
    state: str | None = None
    country: str | None = None
    address: str | None = None
    website: str | None = None
    booking_url: str | None = None


class DoctorAffiliationRead(BaseModel):
    facility: FacilitySummary
    department: str | None = None
    role: str
    is_primary: bool
    schedule_notes: str | None = None


class DoctorRead(BaseModel):
    id: int
    name: str
    specialty: str | None = None
    summary: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    language: str
    website: str | None = None
    booking_url: str | None = None
    accepting_new_patients: bool | None = None
    affiliations: list[DoctorAffiliationRead] = Field(default_factory=list)


class DoctorListResponse(BaseModel):
    count: int
    items: list[DoctorRead]


class FacilityRead(FacilitySummary):
    accepting_new_patients: bool | None = None
    doctor_count: int = 0


class FacilityListResponse(BaseModel):
    count: int
    items: list[FacilityRead]


class SpecialtyCount(BaseModel):
    specialty: str
    doctor_count: int


class SpecialtyListResponse(BaseModel):
    count: int
    items: list[SpecialtyCount]


class ReportInsightBooking(BaseModel):
    doctor_id: int
    doctor_name: str
    specialty: str | None = None
    facility_id: int | None = None
    facility_name: str | None = None
    city: str | None = None
    booking_url: str | None = None
    accepting_new_patients: bool | None = None


class ReportInsightsResponse(BaseModel):
    report_id: int
    status: str
    query_used: str
    related_specialties: list[str] = Field(default_factory=list)
    suggestions: list[RecommendationItem] = Field(default_factory=list)
    videos: list[RecommendationItem] = Field(default_factory=list)
    doctors: list[DoctorRead] = Field(default_factory=list)
    bookings: list[ReportInsightBooking] = Field(default_factory=list)
    safety_note: str
    disclaimer: str
