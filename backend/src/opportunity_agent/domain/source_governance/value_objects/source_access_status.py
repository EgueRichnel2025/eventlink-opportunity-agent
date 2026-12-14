"""Distinct operational and governance states for an external source."""

from enum import StrEnum


class SourceAccessStatus(StrEnum):
    """Technical availability of a source connector, independent of permission."""

    ENABLED = "ENABLED"
    DEGRADED = "DEGRADED"
    RATE_LIMITED = "RATE_LIMITED"
    AUTH_REQUIRED = "AUTH_REQUIRED"
    UNAVAILABLE = "UNAVAILABLE"
    DISABLED = "DISABLED"


class SourceGovernanceStatus(StrEnum):
    """Approval state of a source/method/content/purpose authorization scope."""

    APPROVED = "APPROVED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    SUSPENDED = "SUSPENDED"
    REJECTED = "REJECTED"
