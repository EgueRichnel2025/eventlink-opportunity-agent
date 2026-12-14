"""Source-versioned extracted assertions and field-level assessments."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import cast

from opportunity_agent.domain.assertions.entities.evidence import Evidence
from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id

_FIELD_PATH = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*$")

AssertionScalar = str | int | Decimal | bool | date | datetime
AssertionValue = AssertionScalar | tuple[str, ...]


def _require_aware(value: datetime, field: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject(f"{field} must be timezone-aware.")


def _validate_field_path(value: str) -> str:
    normalized = value.strip()
    if not _FIELD_PATH.fullmatch(normalized):
        raise InvalidValueObject("Assertion field path must use normalized dotted identifiers.")
    return normalized


def _validate_value(value: object) -> None:
    if type(value) is str:
        if not value.strip():
            raise InvalidValueObject("Assertion string values must not be blank.")
        return
    if type(value) in (int, bool, date, datetime) or type(value) is Decimal:
        if type(value) is Decimal and not value.is_finite():
            raise InvalidValueObject("Assertion decimal values must be finite.")
        if type(value) is datetime:
            _require_aware(value, "assertion datetime value")
        return
    if type(value) is tuple:
        items = cast(tuple[object, ...], value)
        if items and all(type(item) is str and bool(item.strip()) for item in items):
            return
    raise InvalidValueObject(
        "Assertion value must be a supported normalized scalar or non-empty string tuple."
    )


def _validate_evidence_set(
    evidence: tuple[Evidence, ...],
    *,
    source_item_id: EntityId,
    source_item_version: int,
) -> tuple[Evidence, ...]:
    normalized = tuple(evidence)
    if not normalized:
        raise InvariantViolation(
            "ASSERTION_REQUIRES_EVIDENCE",
            "An extracted assertion must reference at least one evidence observation.",
        )
    if any(type(item) is not Evidence for item in normalized):
        raise InvalidValueObject("Assertion evidence must contain Evidence records.")
    if len({item.evidence_id for item in normalized}) != len(normalized):
        raise InvariantViolation(
            "DUPLICATE_ASSERTION_EVIDENCE",
            "An extracted assertion cannot repeat the same evidence record.",
        )
    for item in normalized:
        if item.source_item_id != source_item_id or item.source_item_version != source_item_version:
            raise InvariantViolation(
                "ASSERTION_EVIDENCE_SOURCE_MISMATCH",
                "Assertion evidence must refer to the same source item and version.",
            )
    return normalized


@dataclass(frozen=True, slots=True)
class ExtractedAssertion:
    """One explicit or inferred field value extracted from one source version."""

    assertion_id: EntityId
    source_item_id: EntityId
    source_item_version: int
    field_path: str
    value: AssertionValue
    status: AssertionStatus
    evidence: tuple[Evidence, ...]
    confidence: Decimal
    analyzer_version: str
    prompt_version: str
    schema_version: str
    extracted_at: datetime
    inference_rule: str | None = None

    def __post_init__(self) -> None:
        if type(self.source_item_version) is not int or self.source_item_version < 1:
            raise InvalidValueObject("Assertion source item version must be a positive integer.")
        object.__setattr__(self, "field_path", _validate_field_path(self.field_path))
        _validate_value(self.value)
        if type(self.status) is not AssertionStatus:
            raise InvalidValueObject("Extracted assertion status must be EXPLICIT or INFERRED.")
        if self.status not in {AssertionStatus.EXPLICIT, AssertionStatus.INFERRED}:
            raise InvalidValueObject("An extracted assertion must be EXPLICIT or INFERRED.")
        evidence = _validate_evidence_set(
            self.evidence,
            source_item_id=self.source_item_id,
            source_item_version=self.source_item_version,
        )
        object.__setattr__(self, "evidence", evidence)
        if type(self.confidence) is not Decimal or not self.confidence.is_finite():
            raise InvalidValueObject("Assertion confidence must be a finite Decimal.")
        if not Decimal(0) <= self.confidence <= Decimal(1):
            raise InvalidValueObject("Assertion confidence must be between zero and one.")
        for field in ("analyzer_version", "prompt_version", "schema_version"):
            normalized = getattr(self, field).strip()
            if not normalized:
                raise InvalidValueObject(f"{field} must not be blank.")
            object.__setattr__(self, field, normalized)
        if self.status is AssertionStatus.EXPLICIT and self.inference_rule is not None:
            raise InvariantViolation(
                "EXPLICIT_ASSERTION_HAS_INFERENCE_RULE",
                "An explicit assertion cannot declare an inference rule.",
            )
        if self.status is AssertionStatus.INFERRED:
            rule = self.inference_rule.strip() if self.inference_rule else None
            if not rule:
                raise InvalidValueObject("An inferred assertion requires a named inference rule.")
            object.__setattr__(self, "inference_rule", rule)
        _require_aware(self.extracted_at, "extracted_at")

    @classmethod
    def create(
        cls,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        field_path: str,
        value: AssertionValue,
        status: AssertionStatus,
        evidence: tuple[Evidence, ...],
        confidence: Decimal,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
        extracted_at: datetime,
        inference_rule: str | None = None,
    ) -> ExtractedAssertion:
        """Create a source-versioned extraction claim with a fresh identifier."""
        return cls(
            assertion_id=new_entity_id(),
            source_item_id=source_item_id,
            source_item_version=source_item_version,
            field_path=field_path,
            value=value,
            status=status,
            evidence=evidence,
            confidence=confidence,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
            extracted_at=extracted_at,
            inference_rule=inference_rule,
        )


@dataclass(frozen=True, slots=True)
class FieldAssertionAssessment:
    """Field-level consolidation, including missing and conflicting outcomes."""

    field_path: str
    status: AssertionStatus
    assertions: tuple[ExtractedAssertion, ...] = ()
    reason: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "field_path", _validate_field_path(self.field_path))
        if type(self.status) is not AssertionStatus:
            raise InvalidValueObject("Field assessment status must be an AssertionStatus.")
        assertions = tuple(self.assertions)
        if any(type(item) is not ExtractedAssertion for item in assertions):
            raise InvalidValueObject("Field assessment must contain extracted assertions.")
        if any(item.field_path != self.field_path for item in assertions):
            raise InvariantViolation(
                "FIELD_ASSESSMENT_PATH_MISMATCH",
                "Every assertion in a field assessment must use the same field path.",
            )
        if len({item.assertion_id for item in assertions}) != len(assertions):
            raise InvariantViolation(
                "DUPLICATE_FIELD_ASSERTION",
                "A field assessment cannot contain the same assertion more than once.",
            )

        if self.status is AssertionStatus.MISSING:
            if assertions:
                raise InvariantViolation(
                    "MISSING_FIELD_HAS_ASSERTIONS",
                    "A missing field assessment cannot contain extracted assertions.",
                )
            if self.reason is None or not self.reason.strip():
                raise InvalidValueObject("A missing field assessment requires an explicit reason.")
        elif self.status is AssertionStatus.CONFLICTING:
            distinct_values = {item.value for item in assertions}
            if len(distinct_values) < 2:
                raise InvariantViolation(
                    "CONFLICTING_FIELD_REQUIRES_DIFFERENT_VALUES",
                    "A conflicting field assessment requires at least two distinct values.",
                )
        elif self.status in {AssertionStatus.EXPLICIT, AssertionStatus.INFERRED}:
            if not assertions:
                raise InvariantViolation(
                    "PRESENT_FIELD_REQUIRES_ASSERTIONS",
                    "A present field assessment requires at least one extracted assertion.",
                )
            if len({item.value for item in assertions}) > 1:
                raise InvariantViolation(
                    "NONCONFLICTING_FIELD_HAS_DIFFERENT_VALUES",
                    "Different asserted values must be represented as CONFLICTING.",
                )
            expected_type = self.status
            if any(item.status is not expected_type for item in assertions):
                raise InvariantViolation(
                    "FIELD_ASSERTION_TYPE_MISMATCH",
                    "Field assessment and extracted assertion epistemic types must agree.",
                )
        object.__setattr__(self, "assertions", assertions)
        if self.reason is not None:
            normalized_reason = self.reason.strip()
            object.__setattr__(self, "reason", normalized_reason or None)

    @property
    def value(self) -> AssertionValue | None:
        """Return a candidate value only when the field is not missing/conflicting."""
        if self.status in {AssertionStatus.MISSING, AssertionStatus.CONFLICTING}:
            return None
        return self.assertions[0].value
