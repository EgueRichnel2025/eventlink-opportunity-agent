"""PostgreSQL mapping for auditable, source-versioned official page reviews."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class OfficialOpportunityPageReviewModel(Base):
    """One provider-page review, retaining labelled facts but never the full HTML page."""

    __tablename__ = "official_opportunity_page_reviews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["official_source_id"],
            ["source_authorizations.source_id"],
            name="fk_official_page_reviews_provider_source",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["rss_source_id"],
            ["source_authorizations.source_id"],
            name="fk_official_page_reviews_rss_source",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_official_page_reviews_rss_item_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "source_item_version >= 1",
            name="ck_official_page_reviews_positive_item_version",
        ),
        CheckConstraint(
            "official_source_id <> rss_source_id",
            name="ck_official_page_reviews_distinct_sources",
        ),
        CheckConstraint(
            "http_status = 200",
            name="ck_official_page_reviews_success_status",
        ),
        CheckConstraint(
            "content_type = 'text/html'",
            name="ck_official_page_reviews_html_content_type",
        ),
        CheckConstraint(
            "bytes_received >= 0",
            name="ck_official_page_reviews_nonnegative_bytes",
        ),
        CheckConstraint(
            "reviewed_at >= fetched_at",
            name="ck_official_page_reviews_review_time_order",
        ),
        CheckConstraint(
            "requested_url LIKE 'https://%' AND final_url LIKE 'https://%' "
            "AND requested_url = final_url",
            name="ck_official_page_reviews_https_same_url",
        ),
        CheckConstraint(
            "jsonb_typeof(official_assessments) = 'array'",
            name="ck_official_page_reviews_assessments_array",
        ),
        CheckConstraint(
            "jsonb_typeof(comparisons) = 'array'",
            name="ck_official_page_reviews_comparisons_array",
        ),
        CheckConstraint(
            "length(btrim(expected_hostname)) > 0 "
            "AND length(btrim(official_analyzer_version)) > 0 "
            "AND length(btrim(rss_analyzer_version)) > 0 "
            "AND length(btrim(rss_prompt_version)) > 0 "
            "AND length(btrim(rss_schema_version)) > 0",
            name="ck_official_page_reviews_nonblank_metadata",
        ),
        Index(
            "ix_official_page_reviews_provider_source_reviewed",
            "official_source_id",
            "reviewed_at",
        ),
        Index(
            "ix_official_page_reviews_rss_item_version",
            "source_item_id",
            "source_item_version",
        ),
    )

    review_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    official_source_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    rss_source_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(Integer, nullable=False)
    requested_url: Mapped[str] = mapped_column(Text, nullable=False)
    expected_hostname: Mapped[str] = mapped_column(Text, nullable=False)
    final_url: Mapped[str] = mapped_column(Text, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    http_status: Mapped[int] = mapped_column(Integer, nullable=False)
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    bytes_received: Mapped[int] = mapped_column(Integer, nullable=False)
    official_analyzer_version: Mapped[str] = mapped_column(Text, nullable=False)
    rss_analyzer_version: Mapped[str] = mapped_column(Text, nullable=False)
    rss_prompt_version: Mapped[str] = mapped_column(Text, nullable=False)
    rss_schema_version: Mapped[str] = mapped_column(Text, nullable=False)
    official_assessments: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    comparisons: Mapped[list[dict[str, str]]] = mapped_column(JSONB, nullable=False)


__all__ = ["OfficialOpportunityPageReviewModel"]
