"""Application-owned repository contracts for source publications and the canonical catalog."""

from typing import Protocol

from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.entities.source_item_observation import (
    SourceItemObservation,
)
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity


class SourceItemRepository(Protocol):
    """Version-aware repository for source-scoped publication identities."""

    async def find_matching_identity(self, identity: SourceIdentity) -> SourceItem | None:
        """Find one matching publication without guessing when identity evidence is ambiguous."""

    async def get_current(
        self, source_item_id: EntityId, *, for_update: bool = False
    ) -> SourceItem | None:
        """Return the current immutable content version for one source item."""

    async def list_current_by_source(
        self,
        source_id: EntityId,
        *,
        limit: int,
        offset: int,
        search: str | None = None,
    ) -> tuple[SourceItem, ...]:
        """List current publication versions for one source, newest acquisition first."""
        ...

    async def list_current_by_sources(
        self,
        source_ids: tuple[EntityId, ...],
        *,
        limit: int,
        offset: int,
        search: str | None = None,
    ) -> tuple[SourceItem, ...]:
        """List one globally ordered page across the supplied source IDs."""
        ...

    async def get_version(
        self,
        source_item_id: EntityId,
        version: int,
    ) -> SourceItem | None:
        """Return one exact historical source item version."""

    async def get_versions(
        self,
        references: tuple[tuple[EntityId, int], ...],
    ) -> tuple[SourceItem, ...]:
        """Return exact historical publication versions in the requested reference order."""
        ...

    async def add_initial(self, item: SourceItem) -> None:
        """Persist a new stable publication identity and its first version."""

    async def add_revision(
        self,
        item: SourceItem,
        *,
        expected_previous_version: int,
    ) -> None:
        """Append a source item version after checking its current version and identity."""


class SourceItemObservationRepository(Protocol):
    """Append-only record of each acquisition, including unchanged content."""

    async def add(self, observation: SourceItemObservation) -> None:
        """Persist one observation linked to an exact source-item version."""


class CanonicalOpportunityRepository(Protocol):
    """Version-aware repository for canonical opportunity aggregates."""

    async def get_current(
        self, opportunity_id: EntityId, *, for_update: bool = False
    ) -> CanonicalOpportunity | None:
        """Return the current canonical aggregate; optionally lock it for a decision transaction."""

    async def get_version(
        self,
        opportunity_id: EntityId,
        version: int,
    ) -> CanonicalOpportunity | None:
        """Return one historical opportunity snapshot and its source links at that version."""

    async def list_current_for_source_item(
        self,
        source_item_id: EntityId,
    ) -> tuple[CanonicalOpportunity, ...]:
        """Return every current canonical opportunity linked to this source item."""
        ...

    async def get_linked_source_item_version(
        self,
        opportunity_id: EntityId,
        source_item_id: EntityId,
        *,
        opportunity_version: int | None = None,
    ) -> int | None:
        """Return the exact source version linked in a canonical snapshot.

        When opportunity_version is omitted, inspect the current snapshot.
        Historical matching evaluations must pass the exact canonical version.
        """
        ...

    async def add_initial(self, opportunity: CanonicalOpportunity) -> None:
        """Persist a new candidate aggregate, version one, and all initial source links."""

    async def add_revision(
        self,
        opportunity: CanonicalOpportunity,
        *,
        expected_previous_version: int,
    ) -> None:
        """Append a canonical version and any newly attached source links."""


__all__ = [
    "CanonicalOpportunityRepository",
    "SourceItemObservationRepository",
    "SourceItemRepository",
]
