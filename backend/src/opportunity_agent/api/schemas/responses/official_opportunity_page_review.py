"""Minimized response contract for one persisted official provider page review."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class OfficialPageFieldComparisonResponse(BaseModel):
    """Field-level status without returning page HTML or copied source text."""

    model_config = ConfigDict(extra="forbid")

    field_path: str
    status: str
    reason: str


class OfficialOpportunityPageReviewResponse(BaseModel):
    """Persisted review identity and a compact comparison summary."""

    model_config = ConfigDict(extra="forbid")

    review_id: UUID
    official_source_id: UUID
    rss_source_id: UUID
    source_item_id: UUID
    source_item_version: int
    provider_page_url: str
    reviewed_at: datetime
    comparisons: tuple[OfficialPageFieldComparisonResponse, ...]


__all__ = ["OfficialOpportunityPageReviewResponse", "OfficialPageFieldComparisonResponse"]
