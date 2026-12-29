"""Appointment endpoints (owner-scoped)."""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentListResponse,
    AppointmentRead,
    AppointmentUpdate,
)
from app.services.appointment_service import AppointmentService

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.post("", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED)
def create_appointment(
    payload: AppointmentCreate, user: CurrentUser, db: DbSession
) -> AppointmentRead:
    appointment = AppointmentService(db).create(user.id, payload)
    return AppointmentRead.model_validate(appointment)


@router.get("", response_model=AppointmentListResponse)
def list_appointments(user: CurrentUser, db: DbSession) -> AppointmentListResponse:
    appointments = AppointmentService(db).list_appointments(user.id)
    items = [AppointmentRead.model_validate(item) for item in appointments]
    return AppointmentListResponse(count=len(items), items=items)


@router.get("/{appointment_id}", response_model=AppointmentRead)
def get_appointment(
    appointment_id: int, user: CurrentUser, db: DbSession
) -> AppointmentRead:
    appointment = AppointmentService(db).get_appointment(user.id, appointment_id)
    return AppointmentRead.model_validate(appointment)


@router.patch("/{appointment_id}", response_model=AppointmentRead)
def update_appointment(
    appointment_id: int,
    payload: AppointmentUpdate,
    user: CurrentUser,
    db: DbSession,
) -> AppointmentRead:
    appointment = AppointmentService(db).update(user.id, appointment_id, payload)
    return AppointmentRead.model_validate(appointment)


@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_appointment(
    appointment_id: int, user: CurrentUser, db: DbSession
) -> None:
    AppointmentService(db).delete(user.id, appointment_id)
