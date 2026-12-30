"""Immutable, pre-canonical validation result for one source-item content version."""

import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.validation.entities.opportunity_validation_assessment import (
    OpportunityFieldEvidenceAssessment,
)
from opportunity_agent.domain.validation.value_objects.source_item_validation_status import (
    SourceItemValidationStatus,
)

_CATEGORY_KEY = re.compile(r"^[a-z][a-z0-9_]*$")
_CONTEXT_KEY = re.compile(r"^[a-z][a-z0-9_-]*$")
_SHA256 = re.compile(r"^[a-f0-9]{64}$")


@dataclass(frozen=True, slots=True)
class SourceItemValidationAssessment:
    """One immutable validation decision without a CanonicalOpportunity dependency.

    A missing approved profile is a durable, explicitly non-accepted outcome. It carries
    no rule/profile binding and no fabricated field results. Re-evaluation after a profile
    or governance revision receives a different evaluation key and appends a new snapshot.
    """

    assessment_id: EntityId
    source_item_id: EntityId
    source_id: EntityId
    source_item_version: int
    candidate_category: str
    context_key: str
    status: SourceItemValidationStatus
    policy_version: str
    analyzer_version: str
    prompt_version: str
    schema_version: str
    source_authorization_version: int | None
    validation_profile_id: EntityId | None
    validation_profile_revision: int | None
    validation_profile_version: str | None
    evaluated_at: datetime
    evaluation_key: str
    fields: tuple[OpportunityFieldEvidenceAssessment, ...]
    reasons: tuple[str, ...]

    def __post_init__(self) -> None:
        if (
            type(self.assessment_id) is not UUID
            or type(self.source_item_id) is not UUID
            or type(self.source_id) is not UUID
        ):
            raise InvalidValueObject("Source-item validation identifiers must be UUIDs.")
        if type(self.source_item_version) is not int or self.source_item_version < 1:
            raise InvalidValueObject("Source-item validation version must be positive.")
        if type(self.status) is not SourceItemValidationStatus:
            raise InvalidValueObject("Source-item validation status is not supported.")

        category = self.candidate_category.strip().casefold()
        context_key = self.context_key.strip().casefold()
        if not _CATEGORY_KEY.fullmatch(category):
            raise InvalidValueObject("Candidate category must be a normalized category key.")
        if not _CONTEXT_KEY.fullmatch(context_key):
            raise InvalidValueObject("Validation context must be a normalized context key.")
        object.__setattr__(self, "candidate_category", category)
        object.__setattr__(self, "context_key", context_key)

        for field_name in (
            "policy_version",
            "analyzer_version",
            "prompt_version",
            "schema_version",
        ):
            value = getattr(self, field_name)
            if type(value) is not str or not value.strip():
                raise InvalidValueObject(f"{field_name} must not be blank.")
            object.__setattr__(self, field_name, value.strip())

        if self.source_authorization_version is not None and (
            type(self.source_authorization_version) is not int
            or self.source_authorization_version < 1
        ):
            raise InvalidValueObject("Source authorization version must be positive when present.")
        if self.evaluated_at.tzinfo is None or self.evaluated_at.utcoffset() is None:
            raise InvalidValueObject("Source-item validation timestamp must be timezone-aware.")
        if type(self.evaluation_key) is not str or not _SHA256.fullmatch(self.evaluation_key):
            raise InvalidValueObject("Source-item validation key must be a SHA-256 digest.")

        profile_binding = (
            self.validation_profile_id,
            self.validation_profile_revision,
            self.validation_profile_version,
        )
        if self.status is SourceItemValidationStatus.NO_APPROVED_PROFILE:
            if any(value is not None for value in profile_binding):
                raise InvariantViolation(
                    "NO_PROFILE_ASSESSMENT_HAS_PROFILE_BINDING",
                    "A no-approved-profile decision cannot reference a validation profile.",
                )
            if self.fields:
                raise InvariantViolation(
                    "NO_PROFILE_ASSESSMENT_HAS_FIELD_RESULTS",
                    "A no-approved-profile decision cannot invent profile-based field results.",
                )
            if "no_approved_profile" not in self.reasons:
                raise InvariantViolation(
                    "NO_PROFILE_ASSESSMENT_REASON_REQUIRED",
                    "A no-approved-profile decision must retain its stable reason code.",
                )
        else:
            if any(value is None for value in profile_binding):
                raise InvariantViolation(
                    "SOURCE_ITEM_VALIDATION_PROFILE_REFERENCE_REQUIRED",
                    "A profiled source-item assessment must bind an exact profile revision.",
                )
            if type(self.validation_profile_id) is not UUID:
                raise InvalidValueObject("Validation profile ID must be a UUID.")
            if (
                type(self.validation_profile_revision) is not int
                or self.validation_profile_revision < 1
            ):
                raise InvalidValueObject("Validation profile revision must be positive.")
            if (
                type(self.validation_profile_version) is not str
                or not self.validation_profile_version.strip()
            ):
                raise InvalidValueObject("Validation profile version must not be blank.")
            object.__setattr__(
                self,
                "validation_profile_version",
                self.validation_profile_version.strip(),
            )

        fields = tuple(self.fields)
        if any(type(item) is not OpportunityFieldEvidenceAssessment for item in fields):
            raise InvalidValueObject("Validation fields must be evidence assessment records.")
        if len({item.field_path for item in fields}) != len(fields):
            raise InvariantViolation(
                "DUPLICATE_SOURCE_ITEM_VALIDATION_FIELD",
                "A source-item assessment cannot repeat a field path.",
            )
        if not fields and self.status is not SourceItemValidationStatus.NO_APPROVED_PROFILE:
            raise InvariantViolation(
                "SOURCE_ITEM_VALIDATION_FIELDS_REQUIRED",
                "A profiled source-item assessment must contain its required field outcomes.",
            )

        assertion_ids: set[EntityId] = set()
        evidence_ids: set[EntityId] = set()
        for field in fields:
            if field.source_item_ids not in ((), (self.source_item_id,)):
                raise InvariantViolation(
                    "SOURCE_ITEM_FIELD_SOURCE_MISMATCH",
                    "A source-item field result cannot reference another source item.",
                )
            if field.status.value == "missing":
                if field.assertion_ids or field.evidence_ids:
                    raise InvariantViolation(
                        "MISSING_SOURCE_ITEM_FIELD_HAS_EVIDENCE",
                        "A missing field cannot reference assertions or evidence.",
                    )
            elif field.source_item_ids != (self.source_item_id,):
                raise InvariantViolation(
                    "SOURCE_ITEM_FIELD_SOURCE_MISMATCH",
                    "Every present field result must reference this exact source item.",
                )
            if assertion_ids.intersection(field.assertion_ids):
                raise InvariantViolation(
                    "DUPLICATE_SOURCE_ITEM_VALIDATION_ASSERTION",
                    "An assertion cannot be referenced by multiple field outcomes.",
                )
            if evidence_ids.intersection(field.evidence_ids):
                raise InvariantViolation(
                    "DUPLICATE_SOURCE_ITEM_VALIDATION_EVIDENCE",
                    "Evidence cannot be referenced by multiple field outcomes.",
                )
            assertion_ids.update(field.assertion_ids)
            evidence_ids.update(field.evidence_ids)

        required = tuple(item for item in fields if item.required)
        if self.status is SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION:
            if not required or any(
                item.status.value != "explicit" or not item.has_authoritative_explicit_evidence
                for item in required
            ):
                raise InvariantViolation(
                    "ACCEPTED_SOURCE_ITEM_HAS_UNSATISFIED_REQUIRED_FIELDS",
                    "Every required field needs explicit, authoritative evidence to be accepted.",
                )
            if any(item.status.value == "conflicting" for item in fields):
                raise InvariantViolation(
                    "ACCEPTED_SOURCE_ITEM_HAS_CONFLICTING_FIELDS",
                    "A source item with conflicting assertions cannot be accepted.",
                )
            if self.reasons:
                raise InvariantViolation(
                    "ACCEPTED_SOURCE_ITEM_HAS_REASONS",
                    "An accepted source item cannot retain unresolved validation reasons.",
                )
        else:
            normalized_reasons = tuple(reason.strip() for reason in self.reasons)
            if not normalized_reasons or any(not reason for reason in normalized_reasons):
                raise InvalidValueObject(
                    "A non-accepted source-item decision requires stable reason codes."
                )
            object.__setattr__(self, "reasons", normalized_reasons)
        object.__setattr__(self, "fields", fields)
        object.__setattr__(self, "reasons", tuple(reason.strip() for reason in self.reasons))

    @classmethod
    def create(
        cls,
        *,
        source_item_id: EntityId,
        source_id: EntityId,
        source_item_version: int,
        candidate_category: str,
        context_key: str,
        status: SourceItemValidationStatus,
        policy_version: str,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
        source_authorization_version: int | None,
        validation_profile_id: EntityId | None,
        validation_profile_revision: int | None,
        validation_profile_version: str | None,
        evaluated_at: datetime,
        evaluation_key: str,
        fields: tuple[OpportunityFieldEvidenceAssessment, ...],
        reasons: tuple[str, ...],
    ) -> SourceItemValidationAssessment:
        """Create a new immutable decision with a fresh assessment identifier."""
        return cls(
            assessment_id=new_entity_id(),
            source_item_id=source_item_id,
            source_id=source_id,
            source_item_version=source_item_version,
            candidate_category=candidate_category,
            context_key=context_key,
            status=status,
            policy_version=policy_version,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
            source_authorization_version=source_authorization_version,
            validation_profile_id=validation_profile_id,
            validation_profile_revision=validation_profile_revision,
            validation_profile_version=validation_profile_version,
            evaluated_at=evaluated_at,
            evaluation_key=evaluation_key,
            fields=fields,
            reasons=reasons,
        )


__all__ = ["SourceItemValidationAssessment"]
