"""Immutable, explainable classification of a public opportunity publication."""

from dataclasses import dataclass
from uuid import UUID

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class ClassificationEvidence:
    """One classification explanation and its exact source-version claim references."""

    field: str
    explanation: str
    source_item_id: EntityId | None = None
    source_item_version: int | None = None
    assertion_ids: tuple[EntityId, ...] = ()
    evidence_ids: tuple[EntityId, ...] = ()

    def __post_init__(self) -> None:
        field = self.field.strip()
        explanation = self.explanation.strip()
        if not field or not explanation:
            raise InvalidValueObject(
                "Classification evidence field and explanation must not be blank."
            )
        object.__setattr__(self, "field", field)
        object.__setattr__(self, "explanation", explanation)
        assertion_ids = tuple(self.assertion_ids)
        evidence_ids = tuple(self.evidence_ids)
        object.__setattr__(self, "assertion_ids", assertion_ids)
        object.__setattr__(self, "evidence_ids", evidence_ids)
        has_references = bool(assertion_ids or evidence_ids)
        if not has_references:
            if self.source_item_id is not None or self.source_item_version is not None:
                raise InvariantViolation(
                    "CLASSIFICATION_EVIDENCE_INCOMPLETE_PROVENANCE",
                    "Source provenance requires assertion and evidence references.",
                )
            return
        if (
            type(self.source_item_id) is not UUID
            or type(self.source_item_version) is not int
            or self.source_item_version < 1
            or not assertion_ids
            or not evidence_ids
        ):
            raise InvariantViolation(
                "CLASSIFICATION_EVIDENCE_INCOMPLETE_PROVENANCE",
                "Classification references require a source version, assertions and evidence.",
            )
        if any(type(identifier) is not UUID for identifier in assertion_ids + evidence_ids):
            raise InvalidValueObject("Classification references must use entity identifiers.")
        if len(set(assertion_ids)) != len(assertion_ids) or len(set(evidence_ids)) != len(
            evidence_ids
        ):
            raise InvariantViolation(
                "DUPLICATE_CLASSIFICATION_EVIDENCE_REFERENCE",
                "Classification evidence cannot repeat assertion or evidence identifiers.",
            )


@dataclass(frozen=True, slots=True)
class OpportunityClassification:
    """Rule-based opportunity facets; these are signals, not eligibility decisions."""

    classifier_version: str
    opportunity_type: str
    target_audience: str
    audience_segments: tuple[str, ...]
    student_relevance: str
    student_relevance_score: int | None
    international_individual_eligibility: str
    international_organization_eligibility: str
    foreign_components_allowed: bool | None
    funding_coverage: str
    confidence: str
    evidence: tuple[ClassificationEvidence, ...]


__all__ = ["ClassificationEvidence", "OpportunityClassification"]
