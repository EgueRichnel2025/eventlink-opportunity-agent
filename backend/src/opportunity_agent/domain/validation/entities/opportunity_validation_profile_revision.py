"""Immutable, auditable lifecycle revision for one validation-rule profile."""

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.validation.entities.opportunity_validation_rule_set import (
    OpportunityValidationRuleSet,
)
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)


def _require_aware(value: datetime, field: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject(f"{field} must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class OpportunityValidationProfileRevision:
    """One immutable rule definition and one audited lifecycle decision.

    A profile identity represents one immutable category/context/rule-set version.
    Lifecycle transitions append a new revision with the same identity and rules;
    changing the rule definition requires creating a new profile identity.
    """

    profile_id: EntityId
    revision: int
    rule_set: OpportunityValidationRuleSet
    context_key: str
    status: OpportunityValidationProfileStatus
    recorded_at: datetime
    decided_by: str
    change_reason: str
    reviewed_at: datetime | None = None

    def __post_init__(self) -> None:
        if type(self.profile_id) is not UUID:
            raise InvalidValueObject("Validation profile ID must be a UUID.")
        if type(self.revision) is not int or self.revision < 1:
            raise InvalidValueObject("Validation profile revision must be a positive integer.")
        if type(self.rule_set) is not OpportunityValidationRuleSet:
            raise InvalidValueObject("Validation profile requires an opportunity rule set.")
        if type(self.status) is not OpportunityValidationProfileStatus:
            raise InvalidValueObject("Validation profile status is invalid.")
        _require_aware(self.recorded_at, "recorded_at")
        if self.reviewed_at is not None:
            _require_aware(self.reviewed_at, "reviewed_at")
            if self.reviewed_at > self.recorded_at:
                raise InvariantViolation(
                    "VALIDATION_PROFILE_REVIEW_AFTER_REVISION",
                    "Profile review time cannot follow the revision that records it.",
                )
        context_key = self.context_key.strip().casefold()
        if (
            not context_key
            or any(
                not (character.isascii() and (character.isalnum() or character in "_-"))
                for character in context_key
            )
            or not context_key[0].isalpha()
        ):
            raise InvalidValueObject("Validation profile context key must be a normalized key.")
        decided_by = self.decided_by.strip()
        change_reason = self.change_reason.strip()
        if not decided_by:
            raise InvalidValueObject("Validation profile actor must not be blank.")
        if not change_reason:
            raise InvalidValueObject("Validation profile change reason must not be blank.")
        if self.status in {
            OpportunityValidationProfileStatus.APPROVED,
            OpportunityValidationProfileStatus.RETIRED,
        }:
            if self.reviewed_at is None:
                raise InvariantViolation(
                    "VALIDATION_PROFILE_APPROVAL_REQUIRES_REVIEW",
                    "Approved or retired profiles must retain their approval timestamp.",
                )
        elif self.reviewed_at is not None:
            raise InvariantViolation(
                "VALIDATION_PROFILE_UNREVIEWED_STATE_HAS_REVIEW_TIMESTAMP",
                "Draft and in-review profiles cannot carry an approval timestamp.",
            )
        object.__setattr__(self, "context_key", context_key)
        object.__setattr__(self, "decided_by", decided_by)
        object.__setattr__(self, "change_reason", change_reason)

    @classmethod
    def create_draft(
        cls,
        *,
        rule_set: OpportunityValidationRuleSet,
        context_key: str,
        at: datetime,
        actor_reference: str,
        reason: str,
    ) -> OpportunityValidationProfileRevision:
        """Create a non-usable draft; no approval is inferred from profile creation."""
        return cls(
            profile_id=new_entity_id(),
            revision=1,
            rule_set=rule_set,
            context_key=context_key,
            status=OpportunityValidationProfileStatus.DRAFT,
            recorded_at=at,
            decided_by=actor_reference,
            change_reason=reason,
        )

    def submit_for_review(
        self,
        *,
        at: datetime,
        actor_reference: str,
        reason: str,
    ) -> OpportunityValidationProfileRevision:
        """Submit a draft for owner review without making it usable."""
        self._require_status(OpportunityValidationProfileStatus.DRAFT)
        return self._next(
            status=OpportunityValidationProfileStatus.IN_REVIEW,
            at=at,
            actor_reference=actor_reference,
            reason=reason,
        )

    def approve(
        self,
        *,
        at: datetime,
        actor_reference: str,
        reason: str,
    ) -> OpportunityValidationProfileRevision:
        """Approve a submitted profile and record the exact owner review time."""
        self._require_status(OpportunityValidationProfileStatus.IN_REVIEW)
        return self._next(
            status=OpportunityValidationProfileStatus.APPROVED,
            at=at,
            actor_reference=actor_reference,
            reason=reason,
            reviewed_at=at,
        )

    def retire(
        self,
        *,
        at: datetime,
        actor_reference: str,
        reason: str,
    ) -> OpportunityValidationProfileRevision:
        """Retire an approved profile while preserving its original approval evidence."""
        self._require_status(OpportunityValidationProfileStatus.APPROVED)
        return self._next(
            status=OpportunityValidationProfileStatus.RETIRED,
            at=at,
            actor_reference=actor_reference,
            reason=reason,
            reviewed_at=self.reviewed_at,
        )

    def _require_status(self, expected: OpportunityValidationProfileStatus) -> None:
        if self.status is not expected:
            raise InvariantViolation(
                "VALIDATION_PROFILE_TRANSITION_NOT_ALLOWED",
                f"Cannot transition validation profile from {self.status.value}; "
                f"expected {expected.value}.",
            )

    def _next(
        self,
        *,
        status: OpportunityValidationProfileStatus,
        at: datetime,
        actor_reference: str,
        reason: str,
        reviewed_at: datetime | None = None,
    ) -> OpportunityValidationProfileRevision:
        _require_aware(at, "recorded_at")
        if at < self.recorded_at:
            raise InvariantViolation(
                "VALIDATION_PROFILE_REVISION_OUT_OF_ORDER",
                "A profile revision cannot be recorded before its previous revision.",
            )
        return replace(
            self,
            revision=self.revision + 1,
            status=status,
            recorded_at=at,
            decided_by=actor_reference,
            change_reason=reason,
            reviewed_at=reviewed_at,
        )


__all__ = ["OpportunityValidationProfileRevision"]
