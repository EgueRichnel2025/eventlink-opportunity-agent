"""Read-only opportunity catalog and transparent classification responses."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class OpportunityClassificationEvidenceResponse(BaseModel):
    """One concise explanation tied to an original source field."""

    model_config = ConfigDict(frozen=True)

    field: str
    explanation: str


class OpportunityClassificationResponse(BaseModel):
    """Versioned, explainable rule output; never a legal eligibility determination."""

    model_config = ConfigDict(frozen=True)

    classifier_version: str
    opportunity_type: str
    target_audience: str
    audience_segments: tuple[str, ...]
    student_relevance: str
    student_relevance_score: int | None = Field(default=None, ge=0, le=100)
    international_individual_eligibility: str
    international_organization_eligibility: str
    foreign_components_allowed: bool | None = None
    funding_coverage: str
    confidence: str
    evidence: tuple[OpportunityClassificationEvidenceResponse, ...]


class OpportunityCatalogItemResponse(BaseModel):
    """One source item exposed only after explicit REDISTRIBUTE_CONTENT approval."""

    model_config = ConfigDict(frozen=True)

    source_item_id: UUID
    source_id: UUID
    external_id: str | None
    title: str | None
    agency: str | None
    publication_url: str | None
    published_at: str | None
    source_updated_at: str | None
    retrieved_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)
    classification: OpportunityClassificationResponse
    attribution: str


class OpportunityCatalogPageResponse(BaseModel):
    """Bounded page of Grants.gov publications enriched with source-based facets."""

    items: tuple[OpportunityCatalogItemResponse, ...]
    limit: int
    offset: int
    has_more: bool


__all__ = [
    "OpportunityCatalogItemResponse",
    "OpportunityCatalogPageResponse",
    "OpportunityClassificationEvidenceResponse",
    "OpportunityClassificationResponse",
]
