"""Command to inspect a candidate page under its operator's current authorization."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class InspectOfficialOpportunityPageCommand:
    """Inspect one page URL using the authorization belonging to its operator source."""

    operator_source_id: EntityId
    page_url: str
    purpose: str
