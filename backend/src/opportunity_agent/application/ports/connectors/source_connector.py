"""Application port implemented by concrete source connector adapters."""

from typing import Protocol

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
    ConnectorDiscoveryResult,
    ConnectorHealthResult,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
)


class SourceConnector(Protocol):
    """A configured source adapter with explicit identity and supported access method.

    Adapters perform transport and parsing only. Application workflows must run the
    source-usage preflight before calling either network method.
    """

    @property
    def source_id(self) -> EntityId:
        """Registered source this connector is allowed to represent."""
        ...

    @property
    def connector_id(self) -> str:
        """Stable adapter identifier recorded in provenance and health evidence."""
        ...

    @property
    def access_method(self) -> SourceAccessMethod:
        """Exact access method required in the approved source scope."""
        ...

    @property
    def content_type(self) -> str:
        """Expected feed MIME type used for preflight before any request."""
        ...

    async def check_health(self) -> ConnectorHealthResult:
        """Probe the endpoint and validate that it serves the expected feed."""
        ...

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        """Fetch and normalize a bounded batch of publications."""
        ...

    async def aclose(self) -> None:
        """Release transport resources owned by this configured adapter."""
        ...


__all__ = ["SourceConnector"]
