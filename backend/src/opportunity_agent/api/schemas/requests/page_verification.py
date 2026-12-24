"""HTTP request models for human review of opportunity application pages."""

from pydantic import BaseModel, ConfigDict, Field

from opportunity_agent.domain.opportunities.entities.page_verification import (
    PageReviewDecisionType,
)


class OpportunityPageReviewRequest(BaseModel):
    """Human decision and rationale; reviewer identity comes from verified auth context."""

    model_config = ConfigDict(extra="forbid")

    decision: PageReviewDecisionType
    rationale: str = Field(min_length=12, max_length=2_000)


__all__ = ["OpportunityPageReviewRequest"]
