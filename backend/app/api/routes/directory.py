"""Public demo directory endpoints (doctors, facilities, specialties)."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import DbSession
from app.schemas.directory import (
    DoctorListResponse,
    DoctorRead,
    FacilityListResponse,
    SpecialtyListResponse,
)
from app.services.directory_service import DirectoryService, doctor_to_read

router = APIRouter(prefix="/directory", tags=["directory"])


@router.get("/doctors", response_model=DoctorListResponse)
def list_doctors(
    db: DbSession,
    specialty: str | None = Query(default=None, max_length=128),
    condition: str | None = Query(default=None, max_length=200),
    city: str | None = Query(default=None, max_length=128),
    language: str | None = Query(default=None, max_length=16),
    hospital_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> DoctorListResponse:
    doctors = DirectoryService(db).list_doctors(
        specialty=specialty,
        condition=condition,
        city=city,
        language=language,
        hospital_id=hospital_id,
        limit=limit,
        offset=offset,
    )
    items = [doctor_to_read(doctor) for doctor in doctors]
    return DoctorListResponse(count=len(items), items=items)


@router.get("/doctors/{doctor_id}", response_model=DoctorRead)
def get_doctor(doctor_id: int, db: DbSession) -> DoctorRead:
    return doctor_to_read(DirectoryService(db).get_doctor(doctor_id))


@router.get("/specialties", response_model=SpecialtyListResponse)
def list_specialties(db: DbSession) -> SpecialtyListResponse:
    items = DirectoryService(db).list_specialties()
    return SpecialtyListResponse(count=len(items), items=items)


@router.get("/facilities", response_model=FacilityListResponse)
def list_facilities(db: DbSession) -> FacilityListResponse:
    items = DirectoryService(db).list_facilities()
    return FacilityListResponse(count=len(items), items=items)
