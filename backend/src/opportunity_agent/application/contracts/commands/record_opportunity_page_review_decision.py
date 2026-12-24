"""Input contract for a verified actor's human review of a page inspection."""

from dataclasses import dataclass

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.domain.opportunities.entities.page_verification import (
    PageReviewDecisionType,
)
from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class RecordOpportunityPageReviewDecisionCommand:
    """Record a human decision using a verified actor rather than caller-supplied identity."""

    verification_id: EntityId
    decision: PageReviewDecisionType
    actor: AuthenticatedActor
    rationale: str
