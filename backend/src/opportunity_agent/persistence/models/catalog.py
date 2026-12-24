"""PostgreSQL mappings for source publications and canonical opportunities."""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    literal_column,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class SourceItemModel(Base):
    """Stable publication identity with a pointer to its latest content version."""

    __tablename__ = "source_items"
    __table_args__ = (
        CheckConstraint(
            "current_version >= 1",
            name="ck_source_items_positive_current_version",
        ),
        CheckConstraint(
            "(external_item_id IS NOT NULL AND length(btrim(external_item_id)) > 0) "
            "OR canonical_url IS NOT NULL",
            name="ck_source_items_has_publication_identity",
        ),
        ForeignKeyConstraint(
            ["source_item_id", "current_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_items_current_version",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        Index(
            "uq_source_items_source_external_id",
            "source_id",
            "external_item_id",
            unique=True,
            postgresql_where=(mapped_column("external_item_id", Text).is_not(None)),
        ),
        Index(
            "uq_source_items_source_url_without_external_id",
            "source_id",
            "canonical_url",
            unique=True,
            postgresql_where=(
                mapped_column("external_item_id", Text).is_(None)
                & mapped_column("canonical_url", Text).is_not(None)
            ),
        ),
    )

    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    source_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    external_item_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    canonical_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SourceItemVersionModel(Base):
    """Immutable normalized content and provenance snapshot for one publication version."""

    __tablename__ = "source_item_versions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_item_id"],
            ["source_items.source_item_id"],
            name="fk_source_item_versions_source_item",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_source_item_versions_positive_version",
        ),
        CheckConstraint(
            "content_fingerprint IS NULL OR content_fingerprint ~ '^[A-Fa-f0-9]{64}$'",
            name="ck_source_item_versions_sha256_fingerprint",
        ),
        CheckConstraint(
            "NOT (published_at_date IS NOT NULL AND published_at_instant IS NOT NULL)",
            name="ck_source_item_versions_published_at_precision",
        ),
        CheckConstraint(
            "NOT (source_updated_at_date IS NOT NULL AND source_updated_at_instant IS NOT NULL)",
            name="ck_source_item_versions_source_updated_at_precision",
        ),
        CheckConstraint(
            "jsonb_typeof(completeness) = 'object'",
            name="ck_source_item_versions_completeness_object",
        ),
        Index(
            "ix_source_item_versions_fingerprint",
            "content_fingerprint",
        ),
        Index(
            "ix_source_item_versions_retrieved_at",
            "retrieved_at",
        ),
    )

    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    connector_id: Mapped[str] = mapped_column(Text, nullable=False)
    original_url: Mapped[str] = mapped_column(Text, nullable=False)
    query_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    job_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    content_fingerprint: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    author_label: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_content_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    language_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    published_at_instant: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    source_updated_at_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_updated_at_instant: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completeness: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)


class CanonicalOpportunityModel(Base):
    """Stable opportunity identity with a pointer to its current aggregate version."""

    __tablename__ = "canonical_opportunities"
    __table_args__ = (
        CheckConstraint(
            "current_version >= 1",
            name="ck_canonical_opportunities_positive_current_version",
        ),
        ForeignKeyConstraint(
            ["opportunity_id", "current_version", "current_status"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
                "canonical_opportunity_versions.status",
            ],
            name="fk_canonical_opportunities_current_version",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
    )

    opportunity_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False)
    current_status: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CanonicalOpportunityVersionModel(Base):
    """Immutable title, classification, lifecycle and status-evidence snapshot."""

    __tablename__ = "canonical_opportunity_versions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["opportunity_id"],
            ["canonical_opportunities.opportunity_id"],
            name="fk_canonical_opportunity_versions_opportunity",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_canonical_opportunity_versions_positive_version",
        ),
        CheckConstraint(
            "status IN ('CANDIDATE', 'REVIEW_REQUIRED', 'PUBLISHABLE', 'ACTIVE', "
            "'EXPIRED', 'CANCELLED', 'REJECTED', 'ARCHIVED')",
            name="ck_canonical_opportunity_versions_status",
        ),
        UniqueConstraint(
            "opportunity_id",
            "version",
            "status",
            name="uq_canonical_opportunity_versions_version_status",
        ),
        Index(
            "ix_canonical_opportunity_versions_status_updated",
            "status",
            "updated_at",
        ),
        Index(
            "ix_canonical_opportunity_versions_title_trgm",
            func.lower(literal_column("title")).label("lower_title"),
            postgresql_using="gin",
            postgresql_ops={"lower_title": "gin_trgm_ops"},
        ),
    )

    opportunity_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    organizer: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    application_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    application_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_evidence_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CanonicalOpportunitySourceLinkModel(Base):
    """Version-stamped source membership; prior links remain valid for old snapshots."""

    __tablename__ = "canonical_opportunity_source_links"
    __table_args__ = (
        ForeignKeyConstraint(
            ["opportunity_id", "attached_in_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_opportunity_source_links_opportunity_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_opportunity_source_links_source_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "attached_in_version >= 1 AND source_item_version >= 1",
            name="ck_opportunity_source_links_positive_versions",
        ),
        Index(
            "ix_opportunity_source_links_source_item",
            "source_item_id",
            "opportunity_id",
        ),
    )

    opportunity_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
    )
    source_item_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
    )
    attached_in_version: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_item_version: Mapped[int] = mapped_column(Integer, nullable=False)
    attached_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SourceItemObservationModel(Base):
    """Append-only acquisition event linked to the exact immutable content version."""

    __tablename__ = "source_item_observations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_item_observations_source_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "source_item_version >= 1",
            name="ck_source_item_observations_positive_source_version",
        ),
        Index(
            "ix_source_item_observations_source_retrieved",
            "source_item_id",
            "retrieved_at",
        ),
    )

    observation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(Integer, nullable=False)
    connector_id: Mapped[str] = mapped_column(Text, nullable=False)
    original_url: Mapped[str] = mapped_column(Text, nullable=False)
    query_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    job_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
