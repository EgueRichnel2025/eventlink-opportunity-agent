"""PostgreSQL mapping for durable, per-query source discovery cursors."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class SourceDiscoveryCursorModel(Base):
    """Current offset and last-page evidence for one configured source query."""

    __tablename__ = "source_discovery_cursors"
    __table_args__ = (
        CheckConstraint(
            "next_start_record_num >= 0", name="ck_source_discovery_cursors_next_offset"
        ),
        CheckConstraint("total_results >= 0", name="ck_source_discovery_cursors_total_results"),
        CheckConstraint(
            "last_page_start_record_num >= 0", name="ck_source_discovery_cursors_page_offset"
        ),
        CheckConstraint("last_page_size >= 0", name="ck_source_discovery_cursors_page_size"),
        CheckConstraint(
            "length(query_fingerprint) = 64",
            name="ck_source_discovery_cursors_query_fingerprint",
        ),
        CheckConstraint(
            "length(last_page_fingerprint) = 64",
            name="ck_source_discovery_cursors_page_fingerprint",
        ),
        ForeignKeyConstraint(
            ["source_id"],
            ["source_authorizations.source_id"],
            name="fk_source_discovery_cursors_source",
            ondelete="RESTRICT",
        ),
        Index("ix_source_discovery_cursors_updated_at", "updated_at"),
    )

    source_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    query_fingerprint: Mapped[str] = mapped_column(String(64), primary_key=True)
    next_start_record_num: Mapped[int] = mapped_column(Integer, nullable=False)
    total_results: Mapped[int] = mapped_column(Integer, nullable=False)
    last_page_start_record_num: Mapped[int] = mapped_column(Integer, nullable=False)
    last_page_size: Mapped[int] = mapped_column(Integer, nullable=False)
    last_page_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    next_cursor_token: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


__all__ = ["SourceDiscoveryCursorModel"]
