"""Outcomes of the pre-canonical decision for one validated Source Item."""

from enum import StrEnum


class SourceItemDeduplicationOutcome(StrEnum):
    """Decision returned to the Opportunity Engine before canonical projection."""

    CREATE_NEW = "CREATE_NEW"
    LINK_TO_EXISTING = "LINK_TO_EXISTING"
    AMBIGUOUS = "AMBIGUOUS"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


__all__ = ["SourceItemDeduplicationOutcome"]
