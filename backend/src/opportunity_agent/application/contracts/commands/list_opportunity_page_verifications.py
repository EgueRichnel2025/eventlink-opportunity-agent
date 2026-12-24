"""Input contract for listing page-inspection history for one canonical opportunity."""

from dataclasses import dataclass

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class ListOpportunityPageVerificationsCommand:
    """Bounded list request for a verified project owner."""

    opportunity_id: EntityId
    actor: AuthenticatedActor
    limit: int = 50
    offset: int = 0
