"""Immutable lifecycle event kinds recorded for identity-resolution cases."""

from enum import StrEnum


class MatchResolutionCaseEventType(StrEnum):
    """Events that form the append-only audit trail of one resolution case."""

    OPENED = "opened"
    EVIDENCE_REFRESHED = "evidence_refreshed"
    REOPENED = "reopened"
    EVIDENCE_CHANGED = "evidence_changed"
    REEVALUATION_DEFERRED = "reevaluation_deferred"
    RESOLVED = "resolved"
    SUPERSEDED = "superseded"
