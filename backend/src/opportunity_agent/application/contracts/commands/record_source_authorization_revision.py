"""Input contract for registering or revising a source governance decision."""

from dataclasses import dataclass

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)


@dataclass(frozen=True, slots=True)
class RecordSourceAuthorizationRevisionCommand:
    """Persist one audited decision; ``None`` expected version means first registration."""

    revision: SourceAuthorizationRevision
    actor: AuthenticatedActor
    expected_previous_version: int | None = None
