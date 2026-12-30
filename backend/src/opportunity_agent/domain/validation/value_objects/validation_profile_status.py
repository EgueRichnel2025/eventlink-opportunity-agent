"""Lifecycle status for immutable opportunity-validation profile definitions."""

from enum import StrEnum


class OpportunityValidationProfileStatus(StrEnum):
    """A profile is unusable until an owner explicitly approves it."""

    DRAFT = "DRAFT"
    IN_REVIEW = "IN_REVIEW"
    APPROVED = "APPROVED"
    RETIRED = "RETIRED"


__all__ = ["OpportunityValidationProfileStatus"]
