"""Demo healthcare directory: doctors, facilities, and affiliations.

Everything here is synthetic demo data. A future real deployment can populate
the same tables from a licensed provider directory without changing the API.
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.exceptions import NotFoundError
from app.models.resource import HealthcareResource, ProviderAffiliation
from app.schemas.directory import (
    DoctorAffiliationRead,
    DoctorRead,
    FacilityRead,
    FacilitySummary,
    SpecialtyCount,
)
from app.services.resource_service import _like_pattern

# Heuristic keyword -> specialty map.  This is a demo aid for navigation, not a
# diagnosis or a clinical coding system.  A real product would use a reviewed
# terminology service (e.g. SNOMED/ICD) and local language synonyms.
CONDITION_SPECIALTY_HINTS: dict[str, str] = {
    # Endocrinology / diabetes / thyroid
    "diabetes": "Endocrinology",
    "blood sugar": "Endocrinology",
    "hba1c": "Endocrinology",
    "glucose": "Endocrinology",
    "thyroid": "Endocrinology",
    "tsh": "Endocrinology",
    "insulin": "Endocrinology",
    # Cardiology
    "heart": "Cardiology",
    "cardiac": "Cardiology",
    "cholesterol": "Cardiology",
    "blood pressure": "Cardiology",
    "hypertension": "Cardiology",
    "ldl": "Cardiology",
    "triglyceride": "Cardiology",
    # Pulmonology
    "asthma": "Pulmonology",
    "breathing": "Pulmonology",
    "lung": "Pulmonology",
    "copd": "Pulmonology",
    "cough": "Pulmonology",
    # Dermatology
    "skin": "Dermatology",
    "rash": "Dermatology",
    "acne": "Dermatology",
    "eczema": "Dermatology",
    # Gastroenterology
    "stomach": "Gastroenterology",
    "digestion": "Gastroenterology",
    "acidity": "Gastroenterology",
    "liver": "Gastroenterology",
    "alt": "Gastroenterology",
    "ast": "Gastroenterology",
    # Neurology
    "headache": "Neurology",
    "migraine": "Neurology",
    "seizure": "Neurology",
    "stroke": "Neurology",
    "numbness": "Neurology",
    # Nephrology
    "kidney": "Nephrology",
    "creatinine": "Nephrology",
    "egfr": "Nephrology",
    "urea": "Nephrology",
    # Hematology
    "hemoglobin": "Hematology",
    "anaemia": "Hematology",
    "anemia": "Hematology",
    "platelet": "Hematology",
    # Orthopaedics
    "bone": "Orthopaedics",
    "joint": "Orthopaedics",
    "arthritis": "Orthopaedics",
    "back pain": "Orthopaedics",
    # Eye / ENT / pregnancy / mental health
    "eye": "Ophthalmology",
    "vision": "Ophthalmology",
    "ear": "Otolaryngology",
    "throat": "Otolaryngology",
    "pregnancy": "Obstetrics",
    "anxiety": "Psychiatry",
    "depression": "Psychiatry",
}


def specialties_for_text(text: str) -> list[str]:
    lowered = text.lower()
    found: list[str] = []
    for keyword, specialty in CONDITION_SPECIALTY_HINTS.items():
        if keyword in lowered and specialty not in found:
            found.append(specialty)
    return found


def facility_summary(facility: HealthcareResource) -> FacilitySummary:
    return FacilitySummary(
        id=facility.id,
        name=facility.title,
        resource_type=facility.resource_type,
        city=facility.city,
        state=facility.state,
        country=facility.country,
        address=facility.address,
        website=facility.website,
        booking_url=facility.booking_url,
    )


def doctor_to_read(doctor: HealthcareResource) -> DoctorRead:
    affiliations: list[DoctorAffiliationRead] = []
    for link in sorted(
        doctor.affiliations,
        key=lambda item: (not item.is_primary, item.facility_id),
    ):
        facility = link.facility
        if facility is None or not facility.is_active:
            continue
        affiliations.append(
            DoctorAffiliationRead(
                facility=facility_summary(facility),
                department=link.department,
                role=link.role,
                is_primary=link.is_primary,
                schedule_notes=link.schedule_notes,
            )
        )
    return DoctorRead(
        id=doctor.id,
        name=doctor.title,
        specialty=doctor.specialty,
        summary=doctor.summary,
        city=doctor.city,
        state=doctor.state,
        country=doctor.country,
        language=doctor.language,
        website=doctor.website,
        booking_url=doctor.booking_url,
        accepting_new_patients=doctor.accepting_new_patients,
        affiliations=affiliations,
    )


class DirectoryService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _doctor_stmt(self):
        return (
            select(HealthcareResource)
            .options(
                selectinload(HealthcareResource.affiliations).joinedload(
                    ProviderAffiliation.facility
                )
            )
            .where(
                HealthcareResource.resource_type == "doctor",
                HealthcareResource.is_active.is_(True),
            )
        )

    def list_doctors(
        self,
        *,
        specialty: str | None = None,
        city: str | None = None,
        condition: str | None = None,
        hospital_id: int | None = None,
        language: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[HealthcareResource]:
        stmt = self._doctor_stmt()
        if specialty:
            stmt = stmt.where(
                HealthcareResource.specialty.ilike(
                    _like_pattern(specialty), escape="\\"
                )
            )
        if city:
            stmt = stmt.where(
                HealthcareResource.city.ilike(_like_pattern(city), escape="\\")
            )
        if language:
            stmt = stmt.where(HealthcareResource.language == language)
        if hospital_id is not None:
            stmt = stmt.join(
                ProviderAffiliation,
                ProviderAffiliation.doctor_id == HealthcareResource.id,
            ).where(ProviderAffiliation.facility_id == hospital_id)
        if condition:
            like = _like_pattern(condition)
            condition_filter = or_(
                HealthcareResource.title.ilike(like, escape="\\"),
                HealthcareResource.summary.ilike(like, escape="\\"),
                HealthcareResource.body.ilike(like, escape="\\"),
            )
            mapped = specialties_for_text(condition)
            if mapped:
                condition_filter = or_(
                    condition_filter,
                    HealthcareResource.specialty.in_(mapped),
                )
            stmt = stmt.where(condition_filter)

        stmt = stmt.order_by(HealthcareResource.id).limit(limit).offset(offset)
        return list(self.db.execute(stmt).scalars().unique().all())

    def get_doctor(self, doctor_id: int) -> HealthcareResource:
        stmt = self._doctor_stmt().where(HealthcareResource.id == doctor_id)
        doctor = self.db.execute(stmt).scalar_one_or_none()
        if doctor is None:
            raise NotFoundError("Doctor not found")
        return doctor

    def list_specialties(self) -> list[SpecialtyCount]:
        stmt = (
            select(HealthcareResource.specialty, func.count())
            .where(
                HealthcareResource.resource_type == "doctor",
                HealthcareResource.is_active.is_(True),
                HealthcareResource.specialty.is_not(None),
            )
            .group_by(HealthcareResource.specialty)
            .order_by(HealthcareResource.specialty)
        )
        return [
            SpecialtyCount(specialty=row[0], doctor_count=int(row[1]))
            for row in self.db.execute(stmt)
        ]

    def list_facilities(self) -> list[FacilityRead]:
        counts = (
            select(
                ProviderAffiliation.facility_id.label("facility_id"),
                func.count(ProviderAffiliation.id).label("doctor_count"),
            )
            .join(
                HealthcareResource,
                HealthcareResource.id == ProviderAffiliation.doctor_id,
            )
            .where(
                HealthcareResource.resource_type == "doctor",
                HealthcareResource.is_active.is_(True),
            )
            .group_by(ProviderAffiliation.facility_id)
            .subquery()
        )
        stmt = (
            select(
                HealthcareResource,
                func.coalesce(counts.c.doctor_count, 0),
            )
            .outerjoin(counts, counts.c.facility_id == HealthcareResource.id)
            .where(
                HealthcareResource.resource_type.in_(("hospital", "clinic")),
                HealthcareResource.is_active.is_(True),
            )
            .order_by(HealthcareResource.id)
        )
        items: list[FacilityRead] = []
        for facility, doctor_count in self.db.execute(stmt):
            items.append(
                FacilityRead(
                    **facility_summary(facility).model_dump(),
                    accepting_new_patients=facility.accepting_new_patients,
                    doctor_count=int(doctor_count),
                )
            )
        return items

    def booking_options(
        self, specialties: list[str], *, condition: str | None = None, limit: int = 5
    ) -> list[HealthcareResource]:
        seen: set[int] = set()
        doctors: list[HealthcareResource] = []
        for specialty in specialties:
            for doctor in self.list_doctors(specialty=specialty, limit=3):
                if doctor.id not in seen:
                    seen.add(doctor.id)
                    doctors.append(doctor)
        if not doctors and condition:
            doctors = self.list_doctors(condition=condition, limit=limit)
        return doctors[:limit]


def primary_affiliation(doctor: HealthcareResource) -> ProviderAffiliation | None:
    links = [
        link
        for link in doctor.affiliations
        if link.facility is not None and link.facility.is_active
    ]
    if not links:
        return None
    links.sort(key=lambda item: (not item.is_primary, item.facility_id))
    return links[0]
