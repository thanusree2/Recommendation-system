"""Create tables directly (used for local dev / tests).

In production and normal development use Alembic migrations instead.
"""

from __future__ import annotations

from app.database.base import Base
from app.database.session import engine
from app import models  # noqa: F401  (import registers all models on metadata)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
