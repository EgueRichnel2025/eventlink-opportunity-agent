"""Possible outcomes of a reviewed opportunity-pair comparison."""

from enum import StrEnum


class MatchOutcome(StrEnum):
    """Distinguish identity, difference, uncertainty, and inability to link."""

    SAME_OPPORTUNITY = "same_opportunity"
    DISTINCT_OPPORTUNITY = "distinct_opportunity"
    UNCERTAIN_MATCH = "uncertain_match"
    CANNOT_LINK = "cannot_link"
