"""Command to retrieve version-scoped candidates for one projected source item."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class GenerateOpportunityMatchCandidatesCommand:
    """Identify possible counterparts without deciding whether they are identical."""

    source_item_id: EntityId
    source_item_version: int
    source_opportunity: CanonicalOpportunity
    retrieved_at: datetime | None = None
    limit: int = 25
