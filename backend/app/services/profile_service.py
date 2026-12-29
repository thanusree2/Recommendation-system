"""Patient profile business logic."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.profile import PatientProfile
from app.repositories.profile_repository import ProfileRepository
from app.schemas.profile import ProfileUpdate


class ProfileService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.profiles = ProfileRepository(db)

    def get_or_create(self, user_id: int) -> PatientProfile:
        profile = self.profiles.get_by_user_id(user_id)
        if profile is None:
            profile = self.profiles.create(user_id)
        return profile

    def update(self, user_id: int, payload: ProfileUpdate) -> PatientProfile:
        profile = self.get_or_create(user_id)
        # exclude_unset so a PATCH-like update only touches provided fields.
        data: dict[str, Any] = payload.model_dump(exclude_unset=True)
        if not data:
            return profile
        return self.profiles.update(profile, data)
