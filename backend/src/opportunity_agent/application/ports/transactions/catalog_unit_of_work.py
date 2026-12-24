"""Transactional boundary for source ingestion and canonical catalog mutations."""

from types import TracebackType
from typing import Protocol, Self

from opportunity_agent.application.ports.repositories import (
    OpportunityPageVerificationRepository,
)
from opportunity_agent.application.ports.repositories.catalog_repositories import (
    CanonicalOpportunityRepository,
    SourceItemObservationRepository,
    SourceItemRepository,
)
from opportunity_agent.application.ports.repositories.source_discovery_cursor_repository import (
    SourceDiscoveryCursorRepository,
)
from opportunity_agent.application.ports.repositories.source_governance_repositories import (
    SourceAuthorizationRepository,
)
from opportunity_agent.application.ports.repositories.source_operational_state_repository import (
    SourceOperationalStateRepository,
)


class CatalogUnitOfWork(Protocol):
    """Expose source-item and canonical-opportunity repositories in one transaction.

    Source publication version writes and canonical opportunity changes must commit
    atomically when a workflow changes both aggregates. No network access, document
    extraction, model inference, or EventLink calls may run inside this transaction.
    """

    @property
    def page_verifications(self) -> OpportunityPageVerificationRepository:
        """Repository for append-only application-page observations and human decisions."""
        ...

    @property
    def source_authorizations(self) -> SourceAuthorizationRepository:
        """Repository for source authorization state and immutable review history."""
        ...

    @property
    def source_operational_states(self) -> SourceOperationalStateRepository:
        """Repository for the latest technical status of each registered source."""
        ...

    @property
    def source_discovery_cursors(self) -> SourceDiscoveryCursorRepository:
        """Repository for resumable provider pagination, keyed by source and query."""
        ...

    @property
    def source_items(self) -> SourceItemRepository:
        """Repository for stable source publication identities and immutable versions."""
        ...

    @property
    def source_item_observations(self) -> SourceItemObservationRepository:
        """Repository for append-only acquisition observations."""
        ...

    @property
    def opportunities(self) -> CanonicalOpportunityRepository:
        """Repository for canonical opportunity snapshots and source relationships."""
        ...

    async def __aenter__(self) -> Self:
        """Begin the transaction and expose the catalog repositories."""
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the transaction, rolling back unless it was committed."""
        ...

    async def commit(self) -> None:
        """Commit all catalog writes atomically."""
        ...
