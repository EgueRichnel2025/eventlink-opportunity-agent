"""Repository contract for immutable application-page observations and human decisions."""

from typing import Protocol

from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageReviewDecision,
    OpportunityPageVerification,
)
from opportunity_agent.domain.shared.identifiers import EntityId


class OpportunityPageVerificationRepository(Protocol):
    """Append-only storage for one inspection history and its human review decisions."""

    async def add_verification(self, verification: OpportunityPageVerification) -> None:
        """Persist one immutable automated inspection outcome."""
        ...

    async def get_verification(
        self,
        verification_id: EntityId,
    ) -> OpportunityPageVerification | None:
        """Return one exact immutable page inspection."""
        ...

    async def add_review_decision(self, decision: OpportunityPageReviewDecision) -> None:
        """Append a human review decision without overwriting previous decisions."""
        ...

    async def get_latest_review_decision(
        self,
        verification_id: EntityId,
    ) -> OpportunityPageReviewDecision | None:
        """Return the latest recorded human decision for one page inspection."""
        ...

    async def list_for_opportunity(
        self,
        opportunity_id: EntityId,
        *,
        limit: int,
        offset: int,
    ) -> tuple[OpportunityPageVerification, ...]:
        """List page inspection history for one canonical opportunity, newest first."""
        ...


__all__ = ["OpportunityPageVerificationRepository"]
