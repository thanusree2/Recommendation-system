"""Domain-level exceptions mapped to HTTP responses by the app factory.

Keeping HTTP concerns out of services/repositories makes those layers easier
to unit-test and reuse.
"""

from __future__ import annotations


class AppError(Exception):
    """Base class for expected application errors."""

    status_code: int = 400
    code: str = "app_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"


class AuthenticationError(AppError):
    status_code = 401
    code = "authentication_error"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
