"""Authentication business logic."""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest


@lru_cache
def _dummy_hash() -> str:
    """A valid hash used to equalise login timing for unknown emails."""
    return hash_password("timing-equalisation-dummy-password")


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)

    def register(self, payload: RegisterRequest) -> User:
        if self.users.get_by_email(payload.email):
            raise ConflictError("An account with this email already exists")
        return self.users.create(
            email=payload.email,
            hashed_password=hash_password(payload.password),
            full_name=payload.full_name,
        )

    def authenticate(self, email: str, password: str) -> User:
        user = self.users.get_by_email(email.strip().lower())
        if user is None:
            # Perform a real hash comparison so a missing account and a wrong
            # password take comparable time (reduces the account-enumeration
            # timing signal) and return the same generic error.
            verify_password(password, _dummy_hash())
            raise AuthenticationError("Incorrect email or password")
        if not verify_password(password, user.hashed_password):
            raise AuthenticationError("Incorrect email or password")
        if not user.is_active:
            raise AuthenticationError("This account is inactive")
        return user

    def issue_token(self, user: User) -> tuple[str, int]:
        return create_access_token(subject=user.id, extra_claims={"email": user.email})

    def change_password(self, user: User, current: str, new: str) -> None:
        if not verify_password(current, user.hashed_password):
            raise AuthenticationError("Current password is incorrect")
        self.users.update_password(user, hash_password(new))
