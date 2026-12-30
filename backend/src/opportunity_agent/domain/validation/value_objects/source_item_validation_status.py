"""Pre-canonical evidence decision for one exact source-item version."""

from enum import StrEnum


class SourceItemValidationStatus(StrEnum):
    """Validation result consumed by a later, independent deduplication decision."""

    ACCEPTED_FOR_DEDUPLICATION = "ACCEPTED_FOR_DEDUPLICATION"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    NO_APPROVED_PROFILE = "NO_APPROVED_PROFILE"


__all__ = ["SourceItemValidationStatus"]
