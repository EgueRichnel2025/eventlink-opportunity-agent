"""Result contract for an authorized public opportunity page inspection."""

from dataclasses import dataclass

from opportunity_agent.application.contracts.results.source_item_ingestion_results import (
    PersistNormalizedSourceItemResult,
)
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialPageSnapshot,
)


@dataclass(frozen=True, slots=True)
class InspectOfficialOpportunityPageResult:
    """Fetched page observation and its persisted, source-attributed evidence item."""

    snapshot: OfficialPageSnapshot
    persisted_item: PersistNormalizedSourceItemResult
