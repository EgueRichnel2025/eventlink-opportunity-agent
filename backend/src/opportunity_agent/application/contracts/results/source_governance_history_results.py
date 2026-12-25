"""Application result for a paginated immutable source decision history."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)


@dataclass(frozen=True, slots=True)
class ListSourceGovernanceHistoryResult:
    """Newest-first immutable decisions for one registered source."""

    source_id: EntityId
    revisions: tuple[SourceAuthorizationRevision, ...]
    total_count: int
    limit: int
    offset: int

    def __post_init__(self) -> None:
        if self.total_count < 0:
            raise ValueError("Source history total count cannot be negative.")
        if self.limit < 1 or self.offset < 0:
            raise ValueError("Source history pagination values are invalid.")
        if len(self.revisions) > self.limit:
            raise ValueError("Source history page exceeds its requested limit.")
        if any(revision.authorization.source_id != self.source_id for revision in self.revisions):
            raise ValueError("Source history contains a revision from another source.")


__all__ = ["ListSourceGovernanceHistoryResult"]
