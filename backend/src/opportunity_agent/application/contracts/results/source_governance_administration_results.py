"""Result contracts for administrative source governance actions."""

from dataclasses import dataclass

from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)


@dataclass(frozen=True, slots=True)
class SourceGovernanceAdministrationResult:
    """The immutable decision revision persisted by an administrative action."""

    revision: SourceAuthorizationRevision
