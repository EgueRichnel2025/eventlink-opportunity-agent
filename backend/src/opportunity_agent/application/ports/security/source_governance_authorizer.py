"""Port for authorizing a verified actor to make a governance decision."""

from typing import Protocol

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)


class SourceGovernanceAuthorizer(Protocol):
    """Reject a governance action unless the authenticated actor is permitted."""

    def require_permission(
        self,
        actor: AuthenticatedActor,
        permission: SourceGovernancePermission,
    ) -> None:
        """Return only when the actor is authorized; otherwise raise a denial error."""
        ...


__all__ = ["SourceGovernanceAuthorizer"]
