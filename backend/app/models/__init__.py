"""SQLAlchemy models.

Importing this package registers every model on ``Base.metadata`` so that
Alembic autogenerate and ``create_all`` see the full schema.
"""

from app.models.assessment import RecommendationLog, SymptomAssessment
from app.models.audit import AuditLog
from app.models.chat import Conversation, Message
from app.models.profile import PatientProfile
from app.models.report import ExtractedParameter, MedicalReport
from app.models.resource import (
    Appointment,
    HealthcareResource,
    ProviderAffiliation,
    ResourceSource,
)
from app.models.tracker import Tracker, TrackerEntry
from app.models.user import User

__all__ = [
    "User",
    "PatientProfile",
    "ResourceSource",
    "HealthcareResource",
    "ProviderAffiliation",
    "Appointment",
    "MedicalReport",
    "ExtractedParameter",
    "SymptomAssessment",
    "RecommendationLog",
    "Conversation",
    "Message",
    "Tracker",
    "TrackerEntry",
    "AuditLog",
]
