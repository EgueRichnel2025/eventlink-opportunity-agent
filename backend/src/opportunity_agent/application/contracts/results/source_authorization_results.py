"""Result contracts for source authorization registry writes."""

from dataclasses import dataclass

from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)


@dataclass(frozen=True, slots=True)
class RecordSourceAuthorizationRevisionResult:
    """Confirmed source authorization revision recorded in the registry."""

    revision: SourceAuthorizationRevision
