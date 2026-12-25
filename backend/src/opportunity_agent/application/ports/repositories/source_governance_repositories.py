"""Application-owned repositories for source authorization history."""

from datetime import datetime
from typing import Protocol

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
)


class SourceAuthorizationRepository(Protocol):
    """Versioned source authorization registry with auditable decision history."""

    async def get_current(
        self,
        source_id: EntityId,
        *,
        for_update: bool = False,
    ) -> SourceAuthorizationRevision | None:
        """Return the current authorization snapshot, optionally locking its aggregate."""
        ...

    async def list_current_page(
        self,
        *,
        status: GovernanceStatus | None,
        limit: int,
        offset: int,
        search: str | None = None,
        review_due_before: datetime | None = None,
        operational_status: OperationalStatus | None = None,
        operational_observed_before: datetime | None = None,
    ) -> tuple[tuple[SourceAuthorizationRevision, ...], int]:
        """Return current decisions in stable order and the total filtered count."""
        ...

    async def find_current_approved_by_host(
        self,
        host: str,
    ) -> tuple[SourceAuthorizationRevision, ...]:
        """Return current approved registry entries that explicitly list this exact host.

        Multiple results are intentionally preserved so callers can refuse ambiguous
        ownership instead of selecting an arbitrary source entry.
        """
        ...

    async def get_version(
        self,
        source_id: EntityId,
        version: int,
    ) -> SourceAuthorizationRevision | None:
        """Return one exact historical authorization decision."""
        ...

    async def list_versions(
        self,
        source_id: EntityId,
        *,
        limit: int,
        offset: int,
    ) -> tuple[tuple[SourceAuthorizationRevision, ...], int]:
        """Return one source's immutable decisions newest-first and total history size."""
        ...

    async def add_initial(self, revision: SourceAuthorizationRevision) -> None:
        """Register the source and its first governance decision (version one)."""
        ...

    async def add_revision(
        self,
        revision: SourceAuthorizationRevision,
        *,
        expected_previous_version: int,
    ) -> None:
        """Append a governance decision after a locked compare-and-swap check."""
        ...


__all__ = ["SourceAuthorizationRepository"]
