"""Business lifecycle states for canonical opportunities."""

from enum import StrEnum


class OpportunityStatus(StrEnum):
    """Lifecycle of an opportunity, independent of delivery and task states."""

    CANDIDATE = "CANDIDATE"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    PUBLISHABLE = "PUBLISHABLE"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    ARCHIVED = "ARCHIVED"
