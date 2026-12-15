"""Separate operational availability from governance authorization."""

from enum import StrEnum


class OperationalStatus(StrEnum):
    """Technical state of a source connector, not proof of permission."""

    ENABLED = "ENABLED"
    DEGRADED = "DEGRADED"
    RATE_LIMITED = "RATE_LIMITED"
    AUTH_REQUIRED = "AUTH_REQUIRED"
    UNAVAILABLE = "UNAVAILABLE"
    DISABLED = "DISABLED"


class GovernanceStatus(StrEnum):
    """Authorization state for a documented source usage scope."""

    APPROVED = "APPROVED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    SUSPENDED = "SUSPENDED"
    REJECTED = "REJECTED"


class SourceAccessMethod(StrEnum):
    """Declared method used to access a source."""

    OFFICIAL_API = "OFFICIAL_API"
    PUBLIC_FEED = "PUBLIC_FEED"
    PUBLIC_WEB_PAGE = "PUBLIC_WEB_PAGE"
    SEARCH_PROVIDER = "SEARCH_PROVIDER"
    OTHER_APPROVED = "OTHER_APPROVED"


class SourceOperation(StrEnum):
    """A specific operation that may be included in an approved scope."""

    CHECK_HEALTH = "CHECK_HEALTH"
    DISCOVER = "DISCOVER"
    FETCH_DETAILS = "FETCH_DETAILS"
    STORE_CONTENT = "STORE_CONTENT"
    ANALYZE_CONTENT = "ANALYZE_CONTENT"
    INDEX_CONTENT = "INDEX_CONTENT"
    TRANSFER_MEDIA = "TRANSFER_MEDIA"
    REDISTRIBUTE_CONTENT = "REDISTRIBUTE_CONTENT"
