"""Input contract for recording one automated application-page inspection result."""

from dataclasses import dataclass

from opportunity_agent.domain.opportunities.entities.page_verification import (
    PageInspectionStatus,
)
from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class RecordOpportunityPageVerificationCommand:
    """Record one observation bound to the exact canonical opportunity version."""

    opportunity_id: EntityId
    opportunity_version: int
    requested_url: str
    destination_host: str
    operator_source_id: EntityId | None
    page_source_item_id: EntityId | None
    page_source_item_version: int | None
    status: PageInspectionStatus
    status_reason: str
