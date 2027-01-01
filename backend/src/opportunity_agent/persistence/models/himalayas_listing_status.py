"""Current availability projection and immutable observations for Himalayas listings."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class HimalayasListingStatusModel(Base):
    """Latest provider-confirmed status for one Himalayas publication."""

    __tablename__ = "himalayas_listing_statuses"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'closed')",
            name="ck_himalayas_listing_statuses_status",
        ),
        CheckConstraint(
            "external_job_id ~ '^[a-z0-9][a-z0-9-]{0,119}/[a-z0-9][a-z0-9-]{0,179}$'",
            name="ck_himalayas_listing_statuses_external_id",
        ),
        Index("ix_himalayas_listing_statuses_status_checked", "status", "checked_at"),
    )

    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_authorizations.source_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    external_job_id: Mapped[str] = mapped_column(Text, primary_key=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class HimalayasListingStatusHistoryModel(Base):
    """Append-only record of each provider-confirmed Himalayas status observation."""

    __tablename__ = "himalayas_listing_status_history"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'closed')",
            name="ck_himalayas_listing_status_history_status",
        ),
        CheckConstraint(
            "external_job_id ~ '^[a-z0-9][a-z0-9-]{0,119}/[a-z0-9][a-z0-9-]{0,179}$'",
            name="ck_himalayas_listing_status_history_external_id",
        ),
        Index(
            "ix_himalayas_listing_status_history_source_job_checked",
            "source_id",
            "external_job_id",
            "checked_at",
        ),
    )

    observation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_authorizations.source_id", ondelete="RESTRICT"),
        nullable=False,
    )
    external_job_id: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
