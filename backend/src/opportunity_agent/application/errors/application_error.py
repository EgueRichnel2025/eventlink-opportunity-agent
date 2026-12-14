"""Application-layer errors independent of domain and transport implementations."""

from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    UsageDenialReason,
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

    def __init__(self, source_id: str, reason: UsageDenialReason) -> None:
        super().__init__(
            reason.value,
            f"Source {source_id} cannot be used for this operation: {reason.value}.",
        )
        self.source_id = source_id
        self.reason = reason
