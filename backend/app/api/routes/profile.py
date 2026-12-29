"""Patient profile endpoints (owner-scoped)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.profile import ProfileRead, ProfileUpdate
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=ProfileRead)
def get_profile(user: CurrentUser, db: DbSession) -> ProfileRead:
    profile = ProfileService(db).get_or_create(user.id)
    return ProfileRead.model_validate(profile)


@router.put("", response_model=ProfileRead)
def update_profile(
    payload: ProfileUpdate, user: CurrentUser, db: DbSession
) -> ProfileRead:
    profile = ProfileService(db).update(user.id, payload)
    return ProfileRead.model_validate(profile)
