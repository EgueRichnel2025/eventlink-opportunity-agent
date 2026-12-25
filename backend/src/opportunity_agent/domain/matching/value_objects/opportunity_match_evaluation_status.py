"""Evidence evaluation states, distinct from retrieval and lifecycle states."""

from enum import StrEnum


class OpportunityMatchEvaluationStatus(StrEnum):
    """Explain what the available identity evidence establishes about one candidate."""

    DECISIVE_SAME = "decisive_same"
    DECISIVE_DISTINCT = "decisive_distinct"
    INTERNAL_CONFLICT = "internal_conflict"
    UNCERTAIN = "uncertain"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    STALE_CANDIDATE = "stale_candidate"
