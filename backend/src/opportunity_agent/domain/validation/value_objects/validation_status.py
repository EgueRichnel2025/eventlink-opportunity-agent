"""Evidence-validation levels, deliberately separate from opportunity lifecycle states."""

from enum import StrEnum


class OpportunityValidationStatus(StrEnum):
    """Quality of the evidence currently available for a canonical opportunity."""

    UNVERIFIED = "UNVERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    VERIFIED = "VERIFIED"
    CONFLICTING = "CONFLICTING"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    INVALID = "INVALID"
