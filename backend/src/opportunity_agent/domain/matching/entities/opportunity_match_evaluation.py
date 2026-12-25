"""Immutable, fingerprinted evidence evaluation for one versioned match candidate."""

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.opportunity_match_evaluation_status import (
    OpportunityMatchEvaluationStatus,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id

DEFAULT_EVALUATION_VERSION = "identity-evidence-v1"


@dataclass(frozen=True, slots=True)
class OpportunityMatchEvaluation:
    """One append-only evaluation; it never merges or separates opportunities itself."""

    evaluation_id: EntityId
    candidate: MatchCandidate
    status: OpportunityMatchEvaluationStatus
    suggested_outcome: MatchOutcome | None
    basis: tuple[MatchBasis, ...]
    rationale: str
    compared_source_item_count: int
    evaluated_at: datetime
    evaluation_version: str = DEFAULT_EVALUATION_VERSION

    def __post_init__(self) -> None:
        if type(self.candidate) is not MatchCandidate:
            raise InvalidValueObject("Match evaluation requires a MatchCandidate.")
        if type(self.status) is not OpportunityMatchEvaluationStatus:
            raise InvalidValueObject("Match evaluation status must be declared.")
        if self.suggested_outcome is not None and type(self.suggested_outcome) is not MatchOutcome:
            raise InvalidValueObject("Suggested match outcome must be a MatchOutcome or None.")

        basis = tuple(self.basis)
        if any(type(item) is not MatchBasis for item in basis):
            raise InvalidValueObject("Match evaluation basis must contain MatchBasis values.")
        object.__setattr__(self, "basis", basis)

        if self.status is OpportunityMatchEvaluationStatus.DECISIVE_SAME:
            expected = MatchOutcome.SAME_OPPORTUNITY
        elif self.status is OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT:
            expected = MatchOutcome.DISTINCT_OPPORTUNITY
        elif self.status in {
            OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
            OpportunityMatchEvaluationStatus.UNCERTAIN,
        }:
            expected = MatchOutcome.UNCERTAIN_MATCH
        else:
            expected = None
        if self.suggested_outcome is not expected:
            raise InvalidValueObject(
                "Match evaluation status and suggested outcome are inconsistent."
            )

        if expected is None:
            if basis:
                raise InvalidValueObject(
                    "Stale or insufficient evaluations cannot claim an evidence basis."
                )
        elif not basis:
            raise InvalidValueObject("A suggested match outcome requires an evidence basis.")

        if self.status in {
            OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
            OpportunityMatchEvaluationStatus.UNCERTAIN,
        } and not any(item.criterion is MatchCriterion.UNRESOLVED_IDENTITY for item in basis):
            raise InvalidValueObject(
                "Uncertain evaluations must reference unresolved identity evidence."
            )

        if type(self.compared_source_item_count) is not int or self.compared_source_item_count < 0:
            raise InvalidValueObject("Compared source item count must be a non-negative integer.")
        if self.evaluated_at.tzinfo is None or self.evaluated_at.utcoffset() is None:
            raise InvalidValueObject("Match evaluation timestamp must be timezone-aware.")

        rationale = self.rationale.strip()
        version = self.evaluation_version.strip()
        if not rationale:
            raise InvalidValueObject("Match evaluation rationale must not be blank.")
        if not version or len(version) > 128:
            raise InvalidValueObject("Match evaluation version must contain 1 to 128 characters.")
        object.__setattr__(self, "rationale", rationale)
        object.__setattr__(self, "evaluation_version", version)

    @classmethod
    def create(
        cls,
        *,
        candidate: MatchCandidate,
        status: OpportunityMatchEvaluationStatus,
        suggested_outcome: MatchOutcome | None,
        basis: tuple[MatchBasis, ...],
        rationale: str,
        compared_source_item_count: int,
        evaluated_at: datetime,
        evaluation_version: str = DEFAULT_EVALUATION_VERSION,
    ) -> OpportunityMatchEvaluation:
        """Create a new evaluation record with a fresh audit identifier."""
        return cls(
            evaluation_id=new_entity_id(),
            candidate=candidate,
            status=status,
            suggested_outcome=suggested_outcome,
            basis=basis,
            rationale=rationale,
            compared_source_item_count=compared_source_item_count,
            evaluated_at=evaluated_at,
            evaluation_version=evaluation_version,
        )

    @property
    def fingerprint(self) -> str:
        """Stable idempotency key for retries of the same evidence evaluation."""
        basis = sorted(
            (
                item.criterion.value,
                sorted(str(assertion_id) for assertion_id in item.assertion_ids),
                item.explanation,
            )
            for item in self.basis
        )
        payload = {
            "candidate": [
                str(self.candidate.source_item_id),
                self.candidate.source_item_version,
                str(self.candidate.opportunity_id),
                self.candidate.opportunity_version.value,
                self.candidate.retrieval_version,
            ],
            "status": self.status.value,
            "suggested_outcome": (
                self.suggested_outcome.value if self.suggested_outcome is not None else None
            ),
            "basis": basis,
            "rationale": self.rationale,
            "compared_source_item_count": self.compared_source_item_count,
            "evaluation_version": self.evaluation_version,
        }
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
