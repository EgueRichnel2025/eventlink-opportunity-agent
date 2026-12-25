"""Lifecycle states for autonomous identity-resolution cases."""

from enum import StrEnum


class MatchResolutionCaseStatus(StrEnum):
    """Keep resolution progress distinct from evaluation and canonical opportunity states."""

    WAITING_FOR_EVIDENCE = "waiting_for_evidence"
    READY_FOR_REEVALUATION = "ready_for_reevaluation"
    RESOLVED = "resolved"
    SUPERSEDED = "superseded"


class MatchResolutionTriggerReason(StrEnum):
    """Observable matching conditions that justify opening an identity-resolution case."""

    INTERNAL_IDENTITY_CONFLICT = "internal_identity_conflict"
    IDENTITY_EVIDENCE_UNRESOLVED = "identity_evidence_unresolved"
    IDENTITY_EVIDENCE_MISSING = "identity_evidence_missing"


class MatchResolutionResumeCondition(StrEnum):
    """Conditions that may wake a waiting case without polling unchanged evidence."""

    RELEVANT_EVIDENCE_CHANGED = "relevant_evidence_changed"
