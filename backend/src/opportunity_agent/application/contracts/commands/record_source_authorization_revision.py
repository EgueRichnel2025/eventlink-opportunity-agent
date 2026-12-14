"""Input contract for registering or revising a source governance decision."""

from dataclasses import dataclass

from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)


@dataclass(frozen=True, slots=True)
class RecordSourceAuthorizationRevisionCommand:
    """Persist one audited decision; ``None`` expected version means first registration."""

    revision: SourceAuthorizationRevision
    expected_previous_version: int | None = None
