"""Version-scoped candidate relation; retrieval is not an identity decision."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId


def _require_aware(value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject("Candidate retrieval timestamp must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class MatchCandidate:
    """One source-item/version to canonical-opportunity/version comparison candidate.

    The candidate records how retrieval found the pair. It does not assert
    identity, authorize a merge, or create a match decision. Any retrieval
    score is metadata for candidate ordering only; the decision policy must
    inspect independent evidence and active cannot-link constraints.
    """

    source_item_id: EntityId
    source_item_version: int
    opportunity_id: EntityId
    opportunity_version: OpportunityVersion
    retrieval_methods: frozenset[CandidateRetrievalMethod]
    retrieval_version: str
    retrieved_at: datetime
    retrieval_score: Decimal | None = None

    def __post_init__(self) -> None:
        if type(self.source_item_version) is not int or self.source_item_version < 1:
            raise InvalidValueObject("Candidate source item version must be a positive integer.")
        if type(self.opportunity_version) is not OpportunityVersion:
            raise InvalidValueObject("Candidate opportunity version must be an OpportunityVersion.")
        methods = frozenset(self.retrieval_methods)
        if not methods:
            raise InvalidValueObject("A match candidate must have at least one retrieval method.")
        if any(type(method) is not CandidateRetrievalMethod for method in methods):
            raise InvalidValueObject("Candidate retrieval methods must be declared enum values.")
        object.__setattr__(self, "retrieval_methods", methods)

        version = self.retrieval_version.strip()
        if not version:
            raise InvalidValueObject("Candidate retrieval version must not be blank.")
        object.__setattr__(self, "retrieval_version", version)
        _require_aware(self.retrieved_at)

        if self.retrieval_score is not None:
            if type(self.retrieval_score) is not Decimal or not self.retrieval_score.is_finite():
                raise InvalidValueObject("Candidate retrieval score must be a finite Decimal.")
            if not Decimal(0) <= self.retrieval_score <= Decimal(1):
                raise InvalidValueObject("Candidate retrieval score must be between zero and one.")
            score_exponent = self.retrieval_score.normalize().as_tuple().exponent
            if not isinstance(score_exponent, int):
                raise InvalidValueObject("Candidate retrieval score must be a finite Decimal.")
            if score_exponent < -18:
                raise InvalidValueObject(
                    "Candidate retrieval score supports at most 18 decimal places."
                )
            if not methods & {
                CandidateRetrievalMethod.FULL_TEXT_SEARCH,
                CandidateRetrievalMethod.TRIGRAM_SIMILARITY,
            }:
                raise InvalidValueObject(
                    "A retrieval score requires a scored text-retrieval method."
                )

    @property
    def identity_key(self) -> tuple[EntityId, int, EntityId, OpportunityVersion]:
        """Stable pair/version key for idempotent candidate deduplication."""
        return (
            self.source_item_id,
            self.source_item_version,
            self.opportunity_id,
            self.opportunity_version,
        )

    def is_current(
        self,
        *,
        current_source_item_version: int,
        current_opportunity_version: OpportunityVersion,
    ) -> bool:
        """Check whether the candidate still references both current entity versions."""
        return (
            type(current_source_item_version) is int
            and current_source_item_version == self.source_item_version
            and type(current_opportunity_version) is OpportunityVersion
            and current_opportunity_version == self.opportunity_version
        )
