"""Structured facts that may justify or block an opportunity match decision."""

from enum import StrEnum


class MatchCriterion(StrEnum):
    """Evidence criterion; similarity scores are intentionally not criteria."""

    SAME_TRUSTED_EVENT_IDENTIFIER = "same_trusted_event_identifier"
    SAME_CANONICAL_EVENT_URL = "same_canonical_event_url"
    SAME_ORGANIZER_REFERENCE = "same_organizer_reference"
    SAME_OCCURRENCE_WINDOW = "same_occurrence_window"
    CONFLICTING_TRUSTED_EVENT_IDENTIFIERS = "conflicting_trusted_event_identifiers"
    CONFLICTING_OCCURRENCE_IDENTIFIERS = "conflicting_occurrence_identifiers"
    EXPLICITLY_DISTINCT_DECLARATIONS = "explicitly_distinct_declarations"
    INSUFFICIENT_TRUSTED_EVIDENCE = "insufficient_trusted_evidence"
    UNRESOLVED_IDENTITY = "unresolved_identity"
    SOURCE_GOVERNANCE_BLOCKED = "source_governance_blocked"
