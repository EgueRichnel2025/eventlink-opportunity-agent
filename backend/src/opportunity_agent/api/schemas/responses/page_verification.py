"""HTTP response models for page-inspection history and review decisions."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from opportunity_agent.domain.opportunities.entities.page_verification import (
    PageInspectionStatus,
    PageReviewDecisionType,
)


class OpportunityPageReviewDecisionResponse(BaseModel):
    """One append-only human review action."""

    model_config = ConfigDict(from_attributes=True)

    decision_id: UUID
    verification_id: UUID
    decision: PageReviewDecisionType
    reviewer_reference: str
    rationale: str
    decided_at: datetime


class OpportunityPageVerificationResponse(BaseModel):
    """One automated observation paired with its most recent human decision."""

    model_config = ConfigDict(from_attributes=True)

    verification_id: UUID
    opportunity_id: UUID
    opportunity_version: int
    requested_url: str
    destination_host: str
    operator_source_id: UUID | None
    page_source_item_id: UUID | None
    page_source_item_version: int | None
    status: PageInspectionStatus
    status_reason: str
    observed_at: datetime
    latest_review_decision: OpportunityPageReviewDecisionResponse | None


class OpportunityPageVerificationListResponse(BaseModel):
    """Page of verification history for a canonical opportunity."""

    items: list[OpportunityPageVerificationResponse]


__all__ = [
    "OpportunityPageReviewDecisionResponse",
    "OpportunityPageVerificationListResponse",
    "OpportunityPageVerificationResponse",
]
