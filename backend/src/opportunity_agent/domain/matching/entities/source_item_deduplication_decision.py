"""Immutable pre-canonical identity decision for one validated Source Item version."""

import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from opportunity_agent.domain.matching.entities.source_item_deduplication_candidate_evaluation import (  # noqa: E501
    SourceItemDeduplicationCandidateEvaluation,
)
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.source_item_deduplication_outcome import (
    SourceItemDeduplicationOutcome,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id

_SHA256 = re.compile(r"^[a-f0-9]{64}$")


@dataclass(frozen=True, slots=True)
class SourceItemDeduplicationDecision:
    """Append-only decision independent of the canonical opportunity lifecycle."""

    decision_id: EntityId
    evaluation_key: str
    source_item_id: EntityId
    source_item_version: int
    validation_assessment_id: EntityId
    outcome: SourceItemDeduplicationOutcome
    candidates: tuple[SourceItemDeduplicationCandidateEvaluation, ...]
    selected_opportunity_id: EntityId | None
    selected_opportunity_version: OpportunityVersion | None
    strategy_version: str
    evaluated_at: datetime
    reasons: tuple[str, ...]

    def __post_init__(self) -> None:
        if any(
            type(value) is not UUID
            for value in (self.decision_id, self.source_item_id, self.validation_assessment_id)
        ):
            raise InvalidValueObject("Deduplication decision identifiers must be UUIDs.")
        if type(self.source_item_version) is not int or self.source_item_version < 1:
            raise InvalidValueObject("Deduplication source-item version must be positive.")
        if type(self.outcome) is not SourceItemDeduplicationOutcome:
            raise InvalidValueObject("Deduplication outcome is not supported.")
        if type(self.evaluation_key) is not str or not _SHA256.fullmatch(self.evaluation_key):
            raise InvalidValueObject("Deduplication evaluation key must be a SHA-256 digest.")
        strategy = self.strategy_version.strip()
        if not strategy:
            raise InvalidValueObject("Deduplication strategy version must not be blank.")
        object.__setattr__(self, "strategy_version", strategy)
        if self.evaluated_at.tzinfo is None or self.evaluated_at.utcoffset() is None:
            raise InvalidValueObject("Deduplication timestamp must be timezone-aware.")

        candidates = tuple(self.candidates)
        if any(type(item) is not SourceItemDeduplicationCandidateEvaluation for item in candidates):
            raise InvalidValueObject("Decision candidates must be candidate evaluation records.")
        if any(
            item.candidate.source_item_id != self.source_item_id
            or item.candidate.source_item_version != self.source_item_version
            for item in candidates
        ):
            raise InvariantViolation(
                "DEDUPLICATION_CANDIDATE_SOURCE_MISMATCH",
                "Every candidate must belong to the exact Source Item version being evaluated.",
            )
        candidate_ids = [item.candidate.opportunity_id for item in candidates]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise InvariantViolation(
                "DUPLICATE_DEDUPLICATION_CANDIDATE",
                "A decision cannot evaluate the same canonical opportunity more than once.",
            )
        object.__setattr__(self, "candidates", candidates)

        target_binding = (self.selected_opportunity_id, self.selected_opportunity_version)
        if all(value is None for value in target_binding):
            pass
        elif any(value is None for value in target_binding):
            raise InvariantViolation(
                "INCOMPLETE_DEDUPLICATION_TARGET",
                "A selected canonical target must include both ID and version.",
            )
        else:
            if type(self.selected_opportunity_id) is not UUID:
                raise InvalidValueObject("Selected opportunity ID must be a UUID.")
            if type(self.selected_opportunity_version) is not OpportunityVersion:
                raise InvalidValueObject("Selected opportunity version is invalid.")

        if self.outcome is SourceItemDeduplicationOutcome.LINK_TO_EXISTING:
            if self.selected_opportunity_id is None:
                raise InvariantViolation(
                    "LINK_DECISION_REQUIRES_TARGET",
                    "LINK_TO_EXISTING requires one selected canonical opportunity.",
                )
            matches = tuple(
                item
                for item in candidates
                if item.candidate.opportunity_id == self.selected_opportunity_id
                and item.candidate.opportunity_version == self.selected_opportunity_version
                and item.outcome is MatchOutcome.SAME_OPPORTUNITY
            )
            if len(matches) != 1 or any(
                item is not matches[0] and item.outcome is not MatchOutcome.DISTINCT_OPPORTUNITY
                for item in candidates
            ):
                raise InvariantViolation(
                    "LINK_DECISION_REQUIRES_UNIQUE_DECISIVE_MATCH",
                    (
                        "A link decision requires exactly one candidate with decisive "
                        "same-identity evidence."
                    ),
                )
            if self.reasons:
                raise InvariantViolation(
                    "LINK_DECISION_HAS_UNRESOLVED_REASONS",
                    "A decisive link decision cannot retain unresolved reason codes.",
                )
        elif self.selected_opportunity_id is not None:
            raise InvariantViolation(
                "NON_LINK_DECISION_HAS_TARGET",
                "Only LINK_TO_EXISTING may select a canonical target.",
            )

        reasons = tuple(reason.strip() for reason in self.reasons)
        if any(not reason for reason in reasons) or len(set(reasons)) != len(reasons):
            raise InvalidValueObject("Deduplication reason codes must be nonblank and unique.")
        if (
            self.outcome
            in {
                SourceItemDeduplicationOutcome.AMBIGUOUS,
                SourceItemDeduplicationOutcome.REVIEW_REQUIRED,
            }
            and not reasons
        ):
            raise InvalidValueObject("Ambiguous and review decisions require stable reason codes.")
        if self.outcome is SourceItemDeduplicationOutcome.CREATE_NEW and not reasons:
            raise InvalidValueObject("CREATE_NEW requires an explicit no-match rationale.")
        if self.outcome is SourceItemDeduplicationOutcome.CREATE_NEW and any(
            item.outcome is not MatchOutcome.DISTINCT_OPPORTUNITY for item in candidates
        ):
            raise InvariantViolation(
                "CREATE_NEW_HAS_UNRESOLVED_CANDIDATES",
                "CREATE_NEW is allowed only when every retrieved candidate is decisively distinct.",
            )
        object.__setattr__(self, "reasons", reasons)

    @classmethod
    def create(
        cls,
        *,
        evaluation_key: str,
        source_item_id: EntityId,
        source_item_version: int,
        validation_assessment_id: EntityId,
        outcome: SourceItemDeduplicationOutcome,
        candidates: tuple[SourceItemDeduplicationCandidateEvaluation, ...],
        selected_opportunity_id: EntityId | None = None,
        selected_opportunity_version: OpportunityVersion | None = None,
        strategy_version: str,
        evaluated_at: datetime,
        reasons: tuple[str, ...] = (),
    ) -> SourceItemDeduplicationDecision:
        """Create a new immutable decision with a fresh identifier."""
        return cls(
            decision_id=new_entity_id(),
            evaluation_key=evaluation_key,
            source_item_id=source_item_id,
            source_item_version=source_item_version,
            validation_assessment_id=validation_assessment_id,
            outcome=outcome,
            candidates=candidates,
            selected_opportunity_id=selected_opportunity_id,
            selected_opportunity_version=selected_opportunity_version,
            strategy_version=strategy_version,
            evaluated_at=evaluated_at,
            reasons=reasons,
        )


__all__ = ["SourceItemDeduplicationDecision"]
