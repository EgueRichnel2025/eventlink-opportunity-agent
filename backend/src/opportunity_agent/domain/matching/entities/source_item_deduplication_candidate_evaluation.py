"""Evidence-backed comparison result for one pre-canonical candidate."""

from dataclasses import dataclass

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.shared.errors import InvalidValueObject


@dataclass(frozen=True, slots=True)
class SourceItemDeduplicationCandidateEvaluation:
    """Candidate retrieval metadata plus an independent identity-evidence result."""

    candidate: MatchCandidate
    outcome: MatchOutcome | None
    basis: tuple[MatchBasis, ...]
    rationale: str

    def __post_init__(self) -> None:
        if type(self.candidate) is not MatchCandidate:
            raise InvalidValueObject(
                "Deduplication candidate evaluation requires a MatchCandidate."
            )
        if self.outcome is not None and type(self.outcome) is not MatchOutcome:
            raise InvalidValueObject("Deduplication candidate outcome is not supported.")
        basis = tuple(self.basis)
        if any(type(item) is not MatchBasis for item in basis):
            raise InvalidValueObject(
                "Deduplication candidate basis must contain MatchBasis values."
            )
        if (
            self.outcome in {MatchOutcome.SAME_OPPORTUNITY, MatchOutcome.DISTINCT_OPPORTUNITY}
            and not basis
        ):
            raise InvalidValueObject("A decisive candidate evaluation requires evidence basis.")
        rationale = self.rationale.strip()
        if not rationale:
            raise InvalidValueObject("Deduplication candidate rationale must not be blank.")
        object.__setattr__(self, "basis", basis)
        object.__setattr__(self, "rationale", rationale)


__all__ = ["SourceItemDeduplicationCandidateEvaluation"]
