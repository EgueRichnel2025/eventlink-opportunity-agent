"""Result contracts for page inspection records and human decisions."""

from dataclasses import dataclass

from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageReviewDecision,
    OpportunityPageVerification,
)


@dataclass(frozen=True, slots=True)
class RecordOpportunityPageVerificationResult:
    """The exact immutable automated inspection record persisted by the use case."""

    verification: OpportunityPageVerification


@dataclass(frozen=True, slots=True)
class RecordOpportunityPageReviewDecisionResult:
    """The exact immutable human decision appended to a page inspection."""

    decision: OpportunityPageReviewDecision
