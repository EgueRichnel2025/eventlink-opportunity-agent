"""Application-owned port for the latest technical status of each source."""

from typing import Protocol

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
)


class SourceOperationalStateRepository(Protocol):
    """Persist the latest source health observation independently from authorization.

    Writes may raise RepositoryConcurrencyConflict when a concurrent observation wins.
    """

    async def get_current(self, source_id: EntityId) -> SourceOperationalState | None:
        """Return the latest persisted technical observation, if one exists."""
        ...

    async def get_current_many(
        self,
        source_ids: tuple[EntityId, ...],
    ) -> tuple[SourceOperationalState, ...]:
        """Return current observations for the requested sources that have one."""
        ...

    async def add_initial(self, state: SourceOperationalState) -> None:
        """Store the first observation for a source that is already registered."""
        ...

    async def update(
        self, state: SourceOperationalState, *, expected_previous_version: int
    ) -> None:
        """Replace the current observation after a locked compare-and-swap check."""
        ...


__all__ = ["SourceOperationalStateRepository"]
