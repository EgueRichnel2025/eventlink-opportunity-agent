"""Immutable, version-bound result of deterministic opportunity evidence assessment."""

import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.validation.value_objects.validation_status import (
    OpportunityValidationStatus,
)

_CONTEXT_KEY = re.compile(r"^[a-z][a-z0-9_-]*$")


@dataclass(frozen=True, slots=True)
class OpportunityFieldEvidenceAssessment:
    """Evidence coverage for one normalized field on one canonical opportunity."""

    field_path: str
    status: AssertionStatus
    required: bool
    critical: bool
    source_item_ids: tuple[EntityId, ...]
    assertion_ids: tuple[EntityId, ...]
    evidence_ids: tuple[EntityId, ...]
    has_authoritative_explicit_evidence: bool
    reason: str | None = None

    def __post_init__(self) -> None:
        field_path = self.field_path.strip()
        if not field_path:
            raise InvalidValueObject("Validation field path must not be blank.")
        object.__setattr__(self, "field_path", field_path)
        if type(self.status) is not AssertionStatus:
            raise InvalidValueObject("Validation field status must be an AssertionStatus.")
        if type(self.required) is not bool or type(self.critical) is not bool:
            raise InvalidValueObject("Validation field requirement flags must be booleans.")
        if self.critical and not self.required:
            raise InvariantViolation(
                "CRITICAL_VALIDATION_FIELD_MUST_BE_REQUIRED",
                "A critical validation field must also be required.",
            )
        if type(self.has_authoritative_explicit_evidence) is not bool:
            raise InvalidValueObject("Authoritative evidence flag must be boolean.")

        for name in ("source_item_ids", "assertion_ids", "evidence_ids"):
            identifiers = tuple(getattr(self, name))
            if any(type(identifier) is not UUID for identifier in identifiers):
                raise InvalidValueObject(f"{name} must contain entity identifiers.")
            if len(set(identifiers)) != len(identifiers):
                raise InvariantViolation(
                    "DUPLICATE_VALIDATION_EVIDENCE_REFERENCE",
                    f"{name} cannot contain duplicate identifiers.",
                )
            object.__setattr__(self, name, identifiers)

        has_assertions = bool(self.assertion_ids)
        has_evidence = bool(self.evidence_ids)
        if self.status is AssertionStatus.MISSING:
            if has_assertions or has_evidence:
                raise InvariantViolation(
                    "MISSING_VALIDATION_FIELD_HAS_EVIDENCE",
                    "A missing validation field cannot reference assertions or evidence.",
                )
            if self.reason is None or not self.reason.strip():
                raise InvalidValueObject("A missing validation field requires a reason.")
        elif not self.source_item_ids or not has_assertions or not has_evidence:
            raise InvariantViolation(
                "VALIDATION_FIELD_EVIDENCE_INCOMPLETE",
                "A present or conflicting validation field requires source, assertion, and "
                "evidence IDs.",
            )
        if self.has_authoritative_explicit_evidence and self.status is not AssertionStatus.EXPLICIT:
            raise InvariantViolation(
                "AUTHORITATIVE_VALIDATION_EVIDENCE_NOT_EXPLICIT",
                "Authoritative evidence requires an explicit field assessment.",
            )
        if self.reason is not None:
            normalized_reason = self.reason.strip()
            object.__setattr__(self, "reason", normalized_reason or None)


@dataclass(frozen=True, slots=True)
class OpportunityValidationAssessment:
    """Append-only assessment of one exact canonical opportunity version."""

    assessment_id: EntityId
    opportunity_id: EntityId
    opportunity_version: int
    status: OpportunityValidationStatus
    rule_set_category: str
    rule_set_version: str
    policy_version: str
    evaluated_at: datetime
    fields: tuple[OpportunityFieldEvidenceAssessment, ...]
    reasons: tuple[str, ...]
    validation_profile_id: EntityId | None = None
    validation_profile_revision: int | None = None
    validation_profile_context_key: str | None = None

    def __post_init__(self) -> None:
        if type(self.opportunity_version) is not int or self.opportunity_version < 1:
            raise InvalidValueObject("Validation opportunity version must be positive.")
        if type(self.status) is not OpportunityValidationStatus:
            raise InvalidValueObject("Validation status must be an OpportunityValidationStatus.")
        rule_set_category = self.rule_set_category.strip().casefold()
        rule_set_version = self.rule_set_version.strip()
        policy_version = self.policy_version.strip()
        if not rule_set_category:
            raise InvalidValueObject("Validation rule-set category must not be blank.")
        if not rule_set_version:
            raise InvalidValueObject("Validation rule-set version must not be blank.")
        if not policy_version:
            raise InvalidValueObject("Validation policy version must not be blank.")
        object.__setattr__(self, "rule_set_category", rule_set_category)
        object.__setattr__(self, "rule_set_version", rule_set_version)
        object.__setattr__(self, "policy_version", policy_version)
        if self.evaluated_at.tzinfo is None or self.evaluated_at.utcoffset() is None:
            raise InvalidValueObject("Validation evaluation timestamp must be timezone-aware.")

        profile_binding = (
            self.validation_profile_id,
            self.validation_profile_revision,
            self.validation_profile_context_key,
        )
        if all(value is None for value in profile_binding):
            pass
        elif any(value is None for value in profile_binding):
            raise InvariantViolation(
                "INCOMPLETE_VALIDATION_PROFILE_BINDING",
                "A validation assessment profile binding must include profile ID, revision, "
                "and context.",
            )
        else:
            if type(self.validation_profile_id) is not UUID:
                raise InvalidValueObject("Validation profile ID must be a UUID.")
            if (
                type(self.validation_profile_revision) is not int
                or self.validation_profile_revision < 1
            ):
                raise InvalidValueObject("Validation profile revision must be positive.")
            context_key = self.validation_profile_context_key
            if (
                not isinstance(context_key, str)
                or context_key != context_key.strip().casefold()
                or not _CONTEXT_KEY.fullmatch(context_key)
            ):
                raise InvalidValueObject("Validation profile context key is not normalized.")
        fields = tuple(self.fields)
        if any(type(item) is not OpportunityFieldEvidenceAssessment for item in fields):
            raise InvalidValueObject("Validation assessment requires field evidence results.")
        if len({item.field_path for item in fields}) != len(fields):
            raise InvariantViolation(
                "DUPLICATE_OPPORTUNITY_VALIDATION_FIELD",
                "A validation assessment cannot repeat a field path.",
            )
        object.__setattr__(self, "fields", fields)

        reasons = tuple(reason.strip() for reason in self.reasons if reason.strip())
        if len(set(reasons)) != len(reasons):
            raise InvariantViolation(
                "DUPLICATE_OPPORTUNITY_VALIDATION_REASON",
                "A validation assessment cannot repeat a reason.",
            )
        object.__setattr__(self, "reasons", reasons)

        required_fields = tuple(item for item in fields if item.required)
        if not required_fields:
            raise InvariantViolation(
                "OPPORTUNITY_VALIDATION_REQUIRES_FIELDS",
                "A validation assessment must include at least one required field.",
            )
        if self.status is OpportunityValidationStatus.VERIFIED and any(
            item.required
            and (
                item.status is not AssertionStatus.EXPLICIT
                or not item.has_authoritative_explicit_evidence
            )
            for item in fields
        ):
            raise InvariantViolation(
                "VERIFIED_OPPORTUNITY_HAS_UNSATISFIED_REQUIRED_FIELDS",
                "A verified assessment requires authoritative explicit evidence for every "
                "required field.",
            )

    @classmethod
    def create(
        cls,
        *,
        opportunity_id: EntityId,
        opportunity_version: int,
        status: OpportunityValidationStatus,
        rule_set_category: str,
        rule_set_version: str,
        policy_version: str,
        evaluated_at: datetime,
        fields: tuple[OpportunityFieldEvidenceAssessment, ...],
        reasons: tuple[str, ...],
        validation_profile_id: EntityId | None = None,
        validation_profile_revision: int | None = None,
        validation_profile_context_key: str | None = None,
    ) -> OpportunityValidationAssessment:
        """Create a new immutable assessment with a fresh identifier."""
        return cls(
            assessment_id=new_entity_id(),
            opportunity_id=opportunity_id,
            opportunity_version=opportunity_version,
            status=status,
            rule_set_category=rule_set_category,
            rule_set_version=rule_set_version,
            policy_version=policy_version,
            evaluated_at=evaluated_at,
            fields=fields,
            reasons=reasons,
            validation_profile_id=validation_profile_id,
            validation_profile_revision=validation_profile_revision,
            validation_profile_context_key=validation_profile_context_key,
        )
