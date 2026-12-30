"""Application-owned repository for versioned opportunity-validation profiles."""

from datetime import datetime
from typing import Protocol

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)


class OpportunityValidationProfileRepository(Protocol):
    """Append-only profile registry with a separately queryable current revision."""

    async def get_current(
        self,
        profile_id: EntityId,
        *,
        for_update: bool = False,
    ) -> OpportunityValidationProfileRevision | None:
        """Return the current lifecycle revision for one profile identity."""
        ...

    async def get_approved(
        self,
        *,
        category: str,
        context_key: str,
        at: datetime,
        for_update: bool = False,
    ) -> OpportunityValidationProfileRevision | None:
        """Return the current approved profile effective at the supplied timestamp."""
        ...

    async def get_approved_version(
        self,
        profile_id: EntityId,
        revision: int,
        *,
        at: datetime,
        for_update: bool = False,
    ) -> OpportunityValidationProfileRevision | None:
        """Return the exact approved revision effective at a historical evaluation time."""
        ...

    async def list_current_page(
        self,
        *,
        category: str | None,
        context_key: str | None,
        status: OpportunityValidationProfileStatus | None,
        limit: int,
        offset: int,
    ) -> tuple[tuple[OpportunityValidationProfileRevision, ...], int]:
        """List current profile revisions in stable order and return the filtered count."""
        ...

    async def get_version(
        self,
        profile_id: EntityId,
        revision: int,
    ) -> OpportunityValidationProfileRevision | None:
        """Return one exact immutable profile lifecycle revision."""
        ...

    async def list_versions(
        self,
        profile_id: EntityId,
        *,
        limit: int,
        offset: int,
    ) -> tuple[tuple[OpportunityValidationProfileRevision, ...], int]:
        """List one profile's immutable lifecycle history newest-first."""
        ...

    async def add_initial(self, revision: OpportunityValidationProfileRevision) -> None:
        """Create one profile identity and its initial DRAFT revision."""
        ...

    async def add_revision(
        self,
        revision: OpportunityValidationProfileRevision,
        *,
        expected_previous_revision: int,
    ) -> None:
        """Append the next valid lifecycle transition after a locked compare-and-swap."""
        ...


__all__ = ["OpportunityValidationProfileRepository"]
