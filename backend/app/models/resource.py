"""Healthcare resource catalog, provenance, and appointments."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, utcnow


class ResourceSource(Base):
    """Where a resource came from (API, HTML page, CSV, or synthetic demo)."""

    __tablename__ = "resource_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    license: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attribution: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    resources: Mapped[list["HealthcareResource"]] = relationship(
        back_populates="source"
    )


class HealthcareResource(Base):
    """A hospital, clinic, doctor, article, nutrition, fitness or video item.

    A single unified table keeps the recommendation engine domain-agnostic: the
    healthcare adapter only needs ``resource_type``, ``text``, and identifiers.
    """

    __tablename__ = "healthcare_resources"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("resource_sources.id", ondelete="SET NULL"), nullable=True
    )
    resource_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    specialty: Mapped[str | None] = mapped_column(String(128), nullable=True)
    address: Mapped[str | None] = mapped_column(String(512), nullable=True)
    city: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    state: Mapped[str | None] = mapped_column(String(128), nullable=True)
    country: Mapped[str | None] = mapped_column(String(128), nullable=True)
    contact: Mapped[str | None] = mapped_column(String(255), nullable=True)
    website: Mapped[str | None] = mapped_column(String(512), nullable=True)
    video_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    booking_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    accepting_new_patients: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True
    )
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    tags: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    embedding: Mapped[list | None] = mapped_column(JSON, nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    embedding_dim: Mapped[int | None] = mapped_column(nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # verified | synthetic_demo | unverified
    provenance_status: Mapped[str] = mapped_column(
        String(32), default="synthetic_demo", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    source: Mapped["ResourceSource | None"] = relationship(back_populates="resources")
    affiliations: Mapped[list["ProviderAffiliation"]] = relationship(
        back_populates="doctor",
        foreign_keys="ProviderAffiliation.doctor_id",
        cascade="all, delete-orphan",
    )

    def to_candidate_text(self) -> str:
        parts = [self.title, self.summary or "", self.body or "", self.specialty or ""]
        parts.extend(tag for tag in (self.tags or []) if isinstance(tag, str))
        return " ".join(part for part in parts if part)


class ProviderAffiliation(Base):
    """Links a doctor resource to a hospital/clinic resource.

    Demo records only; a real deployment would populate this from a licensed
    directory or provider API.
    """

    __tablename__ = "provider_affiliations"
    __table_args__ = (
        UniqueConstraint(
            "doctor_id",
            "facility_id",
            name="uq_provider_affiliations_doctor_facility",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("healthcare_resources.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("healthcare_resources.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    department: Mapped[str | None] = mapped_column(String(128), nullable=True)
    role: Mapped[str] = mapped_column(
        String(64), default="Consultant", nullable=False
    )
    is_primary: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    schedule_notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    doctor: Mapped["HealthcareResource"] = relationship(
        foreign_keys=[doctor_id], back_populates="affiliations"
    )
    facility: Mapped["HealthcareResource"] = relationship(
        foreign_keys=[facility_id]
    )


class Appointment(Base):
    """A user-entered appointment record or an external booking link."""

    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    resource_id: Mapped[int | None] = mapped_column(
        ForeignKey("healthcare_resources.id", ondelete="SET NULL"), nullable=True
    )
    doctor_id: Mapped[int | None] = mapped_column(
        ForeignKey("healthcare_resources.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    facility_id: Mapped[int | None] = mapped_column(
        ForeignKey("healthcare_resources.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    provider_name: Mapped[str] = mapped_column(String(255), nullable=False)
    facility_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    specialty: Mapped[str | None] = mapped_column(String(128), nullable=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="planned", nullable=False)
    external_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    booking_source: Mapped[str] = mapped_column(
        String(32), default="manual", nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
