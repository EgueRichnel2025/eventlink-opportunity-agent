"""Application-layer errors independent of domain and transport implementations."""

from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    UsageDenialReason,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)


class ApplicationError(Exception):
    """Base class for expected failures raised while executing application workflows."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class ApplicationResourceNotFound(ApplicationError):
    """Raised when an application command refers to a missing resource."""

    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(
            "APPLICATION_RESOURCE_NOT_FOUND",
            f"{resource} with identifier {identifier} was not found.",
        )
        self.resource = resource
        self.identifier = identifier


class SourceUsageDenied(ApplicationError):
    """Raised when governance or operational policy refuses a source operation."""

    def __init__(
        self,
        source_id: str,
        reason: UsageDenialReason,
        operational_status: OperationalStatus | None = None,
    ) -> None:
        super().__init__(
            reason.value,
            f"Source {source_id} cannot be used for this operation: {reason.value}.",
        )
        self.source_id = source_id
        self.reason = reason
        self.operational_status = operational_status


class SourceGovernancePermissionDenied(ApplicationError):
    """Raised when an authenticated actor is not allowed to change source governance."""

    def __init__(
        self,
        *,
        permission: SourceGovernancePermission,
        reason: str,
    ) -> None:
        super().__init__(
            "SOURCE_GOVERNANCE_PERMISSION_DENIED",
            "The authenticated actor is not permitted to perform this source governance action.",
        )
        self.permission = permission
        self.reason = reason


class SourceGovernanceActorMismatch(ApplicationError):
    """Raised when the audit actor does not match the authenticated identity."""

    def __init__(self) -> None:
        super().__init__(
            "SOURCE_GOVERNANCE_ACTOR_MISMATCH",
            "The audit actor must match the authenticated principal.",
        )


class SourceGovernanceTransitionDenied(ApplicationError):
    """Raised when a governance revision does not represent a permitted lifecycle action."""

    def __init__(self, reason: str) -> None:
        super().__init__(
            "SOURCE_GOVERNANCE_TRANSITION_DENIED",
            "The requested source governance transition is not permitted.",
        )
        self.reason = reason


class InvalidAccessToken(ApplicationError):
    """Raised when a bearer token fails authentication validation."""

    def __init__(self) -> None:
        super().__init__(
            "INVALID_ACCESS_TOKEN",
            "The supplied access token is invalid or expired.",
        )


class AccessTokenVerificationUnavailable(ApplicationError):
    """Raised when trusted token verification cannot be completed safely."""

    def __init__(self) -> None:
        super().__init__(
            "ACCESS_TOKEN_VERIFICATION_UNAVAILABLE",
            "Access-token verification is temporarily unavailable.",
        )
