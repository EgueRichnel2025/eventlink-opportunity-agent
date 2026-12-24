"""Result contract for page-inspection history and its latest human decision."""

from dataclasses import dataclass

from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageReviewDecision,
    OpportunityPageVerification,
)


@dataclass(frozen=True, slots=True)
class OpportunityPageVerificationHistoryItem:
    """One machine observation paired with the latest optional human review."""

    verification: OpportunityPageVerification
    latest_review_decision: OpportunityPageReviewDecision | None


@dataclass(frozen=True, slots=True)
class ListOpportunityPageVerificationsResult:
    """Immutable inspection history ordered newest first."""

    items: tuple[OpportunityPageVerificationHistoryItem, ...]
