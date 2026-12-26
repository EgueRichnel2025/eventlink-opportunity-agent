"""Command to compare an authorized provider page with stored RSS assertions."""

from dataclasses import dataclass

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
)


@dataclass(frozen=True, slots=True)
class ReviewOfficialOpportunityPageCommand:
    """One page review bound to explicit source identities and analyzer versions."""

    actor: AuthenticatedActor
    official_source_id: EntityId
    official_expected_hostname: str
    official_page_url: str
    official_purpose: str
    rss_source_id: EntityId
    rss_access_method: SourceAccessMethod
    rss_content_type: str
    rss_purpose: str
    source_item_id: EntityId
    source_item_version: int
    rss_analyzer_version: str
    rss_prompt_version: str
    rss_schema_version: str
