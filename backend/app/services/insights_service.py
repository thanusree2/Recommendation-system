"""Report-aware suggestions, videos, and demo doctor booking options."""

from __future__ import annotations

from app.core.config import get_settings
from app.models.report import MedicalReport
from app.schemas.directory import (
    ReportInsightBooking,
    ReportInsightsResponse,
)
from app.schemas.recommendation import RecommendationItem
from app.services.directory_service import (
    DirectoryService,
    doctor_to_read,
    primary_affiliation,
    specialties_for_text,
)
from app.services.report_service import ReportService
from app.services.resource_service import ResourceService

SAFETY_NOTE = (
    "These report insights organize educational resources and synthetic demo "
    "directory options. They are not a diagnosis or treatment plan. Confirm "
    "extracted values and any care decision with a qualified clinician."
)

DISCLAIMER = (
    "Directory entries, booking links, and videos are synthetic placeholders. "
    "No real doctor is contacted and no appointment is booked."
)


class InsightsService:
    def __init__(self, db) -> None:
        self.db = db
        self.settings = get_settings()

    def _query(self, report: MedicalReport) -> str:
        parts: list[str] = []
        for parameter in report.parameters:
            value = " ".join(
                item
                for item in (
                    parameter.test_name,
                    parameter.value,
                    parameter.unit,
                )
                if item
            )
            if value:
                parts.append(value)
        if not parts and report.raw_text:
            parts.append(report.raw_text[:800])
        if not parts:
            parts.append(f"{report.filename} general health")
        return " ".join(parts)[:2000]

    def for_report(
        self, *, user_id: int, report_id: int, top_k: int = 6
    ) -> ReportInsightsResponse:
        report = ReportService(self.db).get_report(user_id, report_id)
        query = self._query(report)
        specialties = specialties_for_text(query)

        recommendation = ResourceService(self.db).recommend(
            user_id=user_id,
            query_text=query,
            top_k=top_k,
            backend=self.settings.engine_default_backend,
        )
        suggestions = [
            RecommendationItem(**item) for item in recommendation["items"]
        ]
        videos = [
            item for item in suggestions if item.resource_type == "video"
        ]

        directory = DirectoryService(self.db)
        doctors = directory.booking_options(specialties, condition=query, limit=3)
        bookings: list[ReportInsightBooking] = []
        for doctor in doctors:
            affiliation = primary_affiliation(doctor)
            facility = affiliation.facility if affiliation else None
            bookings.append(
                ReportInsightBooking(
                    doctor_id=doctor.id,
                    doctor_name=doctor.title,
                    specialty=doctor.specialty
                    or (affiliation.department if affiliation else None),
                    facility_id=facility.id if facility else None,
                    facility_name=facility.title if facility else None,
                    city=doctor.city or (facility.city if facility else None),
                    booking_url=doctor.booking_url
                    or (facility.booking_url if facility else None),
                    accepting_new_patients=doctor.accepting_new_patients,
                )
            )

        return ReportInsightsResponse(
            report_id=report.id,
            status=report.status,
            query_used=query,
            related_specialties=specialties,
            suggestions=suggestions,
            videos=videos,
            doctors=[doctor_to_read(doctor) for doctor in doctors],
            bookings=bookings,
            safety_note=SAFETY_NOTE,
            disclaimer=DISCLAIMER,
        )
