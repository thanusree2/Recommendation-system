"""Appointment CRUD (user-entered records / booking links)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError, ValidationError
from app.models.resource import Appointment, HealthcareResource, ProviderAffiliation
from app.schemas.appointment import AppointmentCreate, AppointmentUpdate
from app.services.directory_service import primary_affiliation


class AppointmentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get(self, user_id: int, appointment_id: int) -> Appointment:
        stmt = select(Appointment).where(
            Appointment.id == appointment_id, Appointment.user_id == user_id
        )
        appointment = self.db.execute(stmt).scalar_one_or_none()
        if appointment is None:
            raise NotFoundError("Appointment not found")
        return appointment

    def _doctor(self, doctor_id: int) -> HealthcareResource:
        doctor = self.db.get(HealthcareResource, doctor_id)
        if (
            doctor is None
            or not doctor.is_active
            or doctor.resource_type != "doctor"
        ):
            raise NotFoundError("Doctor not found")
        return doctor

    def _facility(self, facility_id: int) -> HealthcareResource:
        facility = self.db.get(HealthcareResource, facility_id)
        if (
            facility is None
            or not facility.is_active
            or facility.resource_type not in {"hospital", "clinic"}
        ):
            raise NotFoundError("Healthcare facility not found")
        return facility

    def _affiliation(
        self, doctor_id: int, facility_id: int
    ) -> ProviderAffiliation | None:
        stmt = (
            select(ProviderAffiliation)
            .options(joinedload(ProviderAffiliation.facility))
            .where(
                ProviderAffiliation.doctor_id == doctor_id,
                ProviderAffiliation.facility_id == facility_id,
            )
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create(self, user_id: int, payload: AppointmentCreate) -> Appointment:
        data = payload.model_dump()
        doctor: HealthcareResource | None = None
        facility: HealthcareResource | None = None
        affiliation: ProviderAffiliation | None = None

        if data.get("doctor_id") is not None:
            doctor = self._doctor(data["doctor_id"])
        elif data.get("resource_id") is not None:
            resource = self.db.get(HealthcareResource, data["resource_id"])
            if resource is None or not resource.is_active:
                raise NotFoundError("Linked healthcare resource not found")
            if resource.resource_type == "doctor":
                doctor = resource
            elif resource.resource_type in {"hospital", "clinic"}:
                facility = resource
            else:
                raise ValidationError(
                    "resource_id must reference a doctor, hospital, or clinic"
                )

        if doctor is not None:
            if data.get("facility_id") is not None:
                facility = self._facility(data["facility_id"])
                affiliation = self._affiliation(doctor.id, facility.id)
                if affiliation is None:
                    raise ValidationError(
                        "Doctor is not affiliated with the selected facility"
                    )
            else:
                affiliation = primary_affiliation(doctor)
                facility = affiliation.facility if affiliation else None

            data.update(
                doctor_id=doctor.id,
                resource_id=doctor.id,
                provider_name=doctor.title,
                specialty=doctor.specialty
                or (affiliation.department if affiliation else None),
                facility_id=facility.id if facility else None,
                facility_name=facility.title if facility else None,
                booking_source="directory_demo_link",
            )
            if not data.get("external_url"):
                data["external_url"] = doctor.booking_url or (
                    facility.booking_url if facility else None
                )
        else:
            if data.get("facility_id") is not None and facility is None:
                facility = self._facility(data["facility_id"])
            if facility is not None:
                data.update(
                    facility_id=facility.id,
                    facility_name=facility.title,
                )
                if not data.get("external_url"):
                    data["external_url"] = facility.booking_url
            if not (data.get("provider_name") or "").strip():
                raise ValidationError("provider_name or doctor_id is required")
            data["booking_source"] = "manual"

        appointment = Appointment(user_id=user_id, status="planned", **data)
        self.db.add(appointment)
        self.db.commit()
        self.db.refresh(appointment)
        return appointment

    def list_appointments(self, user_id: int) -> list[Appointment]:
        stmt = (
            select(Appointment)
            .where(Appointment.user_id == user_id)
            .order_by(Appointment.created_at.desc(), Appointment.id.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_appointment(self, user_id: int, appointment_id: int) -> Appointment:
        return self._get(user_id, appointment_id)

    def update(
        self, user_id: int, appointment_id: int, payload: AppointmentUpdate
    ) -> Appointment:
        appointment = self._get(user_id, appointment_id)
        for field, value in payload.model_dump(exclude_unset=True).items():
            if field in {"provider_name", "status"} and value is None:
                continue
            setattr(appointment, field, value)
        self.db.commit()
        self.db.refresh(appointment)
        return appointment

    def delete(self, user_id: int, appointment_id: int) -> None:
        appointment = self._get(user_id, appointment_id)
        self.db.delete(appointment)
        self.db.commit()
