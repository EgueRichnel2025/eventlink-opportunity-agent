"""Results returned by application-managed connector workflows."""

from dataclasses import dataclass

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryResult,
    ConnectorHealthResult,
)
from opportunity_agent.application.contracts.results.source_item_ingestion_results import (
    PersistNormalizedSourceItemResult,
)


@dataclass(frozen=True, slots=True)
class CheckSourceConnectorHealthResult:
    """Health probe result after its operational state has been persisted."""

    health: ConnectorHealthResult


@dataclass(frozen=True, slots=True)
class DiscoverSourceItemsResult:
    """Discovery transport result and persistence disposition of every publication."""

    discovery: ConnectorDiscoveryResult
    persisted_items: tuple[PersistNormalizedSourceItemResult, ...]
