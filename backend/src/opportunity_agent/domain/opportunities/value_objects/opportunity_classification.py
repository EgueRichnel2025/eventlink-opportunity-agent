"""Immutable, explainable classification of a public opportunity publication."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ClassificationEvidence:
    """One source-field explanation supporting a classification decision."""

    field: str
    explanation: str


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
