"""Explicit administrative permissions for source governance decisions."""

from enum import StrEnum


class SourceGovernancePermission(StrEnum):
    """Sensitive source governance actions, separate from source usage permissions."""

    VIEW_SOURCE_REGISTRY = "VIEW_SOURCE_REGISTRY"
    VIEW_SOURCE_REGISTRY_HISTORY = "VIEW_SOURCE_REGISTRY_HISTORY"
    REGISTER_SOURCE = "REGISTER_SOURCE"
    APPROVE_SOURCE = "APPROVE_SOURCE"
    REQUEST_SOURCE_REVIEW = "REQUEST_SOURCE_REVIEW"
    SUSPEND_SOURCE = "SUSPEND_SOURCE"
    REJECT_SOURCE = "REJECT_SOURCE"
    REVIEW_OPPORTUNITY_PAGE = "REVIEW_OPPORTUNITY_PAGE"
    VIEW_OPPORTUNITY_PAGE_VERIFICATIONS = "VIEW_OPPORTUNITY_PAGE_VERIFICATIONS"
