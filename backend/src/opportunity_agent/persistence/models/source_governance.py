"""PostgreSQL mappings for source authorization registry and immutable decisions."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class SourceAuthorizationModel(Base):
    """Stable source registry entry with a pointer to its current authorization snapshot."""

    __tablename__ = "source_authorizations"
    __table_args__ = (
        CheckConstraint(
            "current_version >= 1",
            name="ck_source_authorizations_positive_current_version",
        ),
        ForeignKeyConstraint(
            ["source_id", "current_version", "current_status"],
            [
                "source_authorization_versions.source_id",
                "source_authorization_versions.version",
                "source_authorization_versions.governance_status",
            ],
            name="fk_source_authorizations_current_version",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        Index("ix_source_authorizations_current_status", "current_status"),
    )

    source_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False)
    current_status: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SourceAuthorizationVersionModel(Base):
    """Immutable governance scope and decision evidence for one source revision."""

    __tablename__ = "source_authorization_versions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_id"],
            ["source_authorizations.source_id"],
            name="fk_source_authorization_versions_source",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "source_id",
            "version",
            "governance_status",
            name="uq_source_authorization_versions_version_status",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_source_authorization_versions_positive_version",
        ),
        CheckConstraint(
            "governance_status IN ('APPROVED', 'REVIEW_REQUIRED', 'SUSPENDED', 'REJECTED')",
            name="ck_source_authorization_versions_status",
        ),
        CheckConstraint(
            "approved_scope IS NULL OR jsonb_typeof(approved_scope) = 'array'",
            name="ck_source_authorization_versions_scope_array",
        ),
        CheckConstraint(
            "jsonb_typeof(approved_hosts) = 'array'",
            name="ck_source_authorization_versions_approved_hosts_array",
        ),
        CheckConstraint(
            "jsonb_typeof(authoritative_fields) = 'array'",
            name="ck_source_authorization_versions_authoritative_fields_array",
        ),
        CheckConstraint(
            "(governance_status = 'APPROVED' AND approved_scope IS NOT NULL "
            "AND policy_reference IS NOT NULL AND policy_version IS NOT NULL "
            "AND reviewed_at IS NOT NULL) OR governance_status <> 'APPROVED'",
            name="ck_source_authorization_versions_approval_evidence",
        ),
        CheckConstraint(
            "length(btrim(decided_by)) > 0 AND length(btrim(change_reason)) > 0",
            name="ck_source_authorization_versions_audit_evidence",
        ),
        Index(
            "ix_source_authorization_versions_review_due",
            "review_due_at",
            postgresql_where=(mapped_column("review_due_at", DateTime(timezone=True)).is_not(None)),
        ),
        Index(
            "ix_source_authorization_versions_approved_hosts_gin",
            "approved_hosts",
            postgresql_using="gin",
            postgresql_ops={"approved_hosts": "jsonb_path_ops"},
        ),
    )

    source_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    governance_status: Mapped[str] = mapped_column(Text, nullable=False)
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    approved_scope: Mapped[list[dict[str, str]] | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )
    authoritative_fields: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    approved_hosts: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    policy_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    policy_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_by: Mapped[str] = mapped_column(Text, nullable=False)
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)


class SourceOperationalStateModel(Base):
    """Latest mutable technical observation, kept separate from governance history."""

    __tablename__ = "source_operational_states"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ENABLED', 'DEGRADED', 'RATE_LIMITED', 'AUTH_REQUIRED', "
            "'UNAVAILABLE', 'DISABLED')",
            name="ck_source_operational_states_status",
        ),
        CheckConstraint("version >= 1", name="ck_source_operational_states_positive_version"),
        CheckConstraint(
            "length(btrim(observed_by)) > 0 AND length(btrim(change_reason)) > 0",
            name="ck_source_operational_states_audit_evidence",
        ),
        ForeignKeyConstraint(
            ["source_id"],
            ["source_authorizations.source_id"],
            name="fk_source_operational_states_source",
            ondelete="RESTRICT",
        ),
        Index("ix_source_operational_states_status", "status"),
    )
    source_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observed_by: Mapped[str] = mapped_column(Text, nullable=False)
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
