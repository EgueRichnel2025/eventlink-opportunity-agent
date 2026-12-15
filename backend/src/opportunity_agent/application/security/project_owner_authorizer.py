"""Fail-closed authorization of source governance actions by the configured owner."""

from dataclasses import dataclass
from datetime import UTC, datetime

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import SourceGovernancePermissionDenied


@dataclass(frozen=True, slots=True)
class ProjectOwnerSourceGovernanceAuthorizer:
    """Allow sensitive governance decisions only to one configured issuer/subject.

    The owner identity must come from trusted deployment configuration. Empty owner
    configuration is intentionally fail-closed. The actor itself must have been
    produced by an authentication adapter after cryptographic token verification.
    """

    owner_issuer: str | None
    owner_subject: str | None

    def __post_init__(self) -> None:
        if self.owner_issuer is not None:
            object.__setattr__(self, "owner_issuer", self.owner_issuer.strip() or None)
        if self.owner_subject is not None:
            object.__setattr__(self, "owner_subject", self.owner_subject.strip() or None)

    def require_permission(
        self,
        actor: AuthenticatedActor,
        permission: SourceGovernancePermission,
    ) -> None:
        """Authorize exactly the configured project owner; all other actors fail closed."""
        if not self.owner_issuer or not self.owner_subject:
            raise SourceGovernancePermissionDenied(
                permission=permission,
                reason="PROJECT_OWNER_NOT_CONFIGURED",
            )
        now = datetime.now(UTC)
        if actor.authenticated_at > now:
            raise SourceGovernancePermissionDenied(
                permission=permission,
                reason="ACTOR_AUTHENTICATION_TIME_INVALID",
            )
        if actor.issuer != self.owner_issuer or actor.subject != self.owner_subject:
            raise SourceGovernancePermissionDenied(
                permission=permission,
                reason="ACTOR_IS_NOT_PROJECT_OWNER",
            )
