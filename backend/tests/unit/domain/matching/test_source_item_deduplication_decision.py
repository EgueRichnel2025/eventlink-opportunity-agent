"""Domain invariants for pre-canonical Source Item deduplication."""

from datetime import UTC, datetime

import pytest

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.source_item_deduplication_candidate_evaluation import (  # noqa: E501
    SourceItemDeduplicationCandidateEvaluation,
)
from opportunity_agent.domain.matching.entities.source_item_deduplication_decision import (
    SourceItemDeduplicationDecision,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.source_item_deduplication_outcome import (
    SourceItemDeduplicationOutcome,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)


def candidate_eval(outcome, *, target_id=None):
    source_id = new_entity_id()
    basis = (
        (
            MatchBasis(
                criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
                assertion_ids=(new_entity_id(), new_entity_id()),
                explanation="Shared explicit organizer-issued opportunity identifier.",
            ),
        )
        if outcome in {MatchOutcome.SAME_OPPORTUNITY, MatchOutcome.DISTINCT_OPPORTUNITY}
        else ()
    )
    candidate = MatchCandidate(
        source_item_id=source_id,
        source_item_version=1,
        opportunity_id=target_id or new_entity_id(),
        opportunity_version=OpportunityVersion(1),
        retrieval_methods=frozenset({CandidateRetrievalMethod.EXACT_EXTERNAL_IDENTIFIER}),
        retrieval_version="precanonical-test-v1",
        retrieved_at=NOW,
        retrieval_score=None,
    )
    return source_id, SourceItemDeduplicationCandidateEvaluation(
        candidate=candidate,
        outcome=outcome,
        basis=basis,
        rationale="Test candidate rationale.",
    )


def create_decision(source_id, evaluation, *, outcome, selected_id=None, reasons=()):
    return SourceItemDeduplicationDecision.create(
        evaluation_key="c" * 64,
        source_item_id=source_id,
        source_item_version=1,
        validation_assessment_id=new_entity_id(),
        outcome=outcome,
        candidates=(evaluation,),
        selected_opportunity_id=selected_id,
        selected_opportunity_version=OpportunityVersion(1) if selected_id else None,
        strategy_version="precanonical-test-v1",
        evaluated_at=NOW,
        reasons=reasons,
    )


def test_link_to_existing_requires_one_evidence_backed_same_identity_target():
    selected_id, evaluation = candidate_eval(MatchOutcome.SAME_OPPORTUNITY)
    decision = create_decision(
        selected_id,
        evaluation,
        outcome=SourceItemDeduplicationOutcome.LINK_TO_EXISTING,
        selected_id=evaluation.candidate.opportunity_id,
    )
    assert decision.selected_opportunity_id == evaluation.candidate.opportunity_id


def test_link_to_existing_rejects_unresolved_candidate_without_attribute_error():
    source_id, evaluation = candidate_eval(MatchOutcome.UNCERTAIN_MATCH)
    with pytest.raises(InvariantViolation, match="decisive same-identity evidence"):
        create_decision(
            source_id,
            evaluation,
            outcome=SourceItemDeduplicationOutcome.LINK_TO_EXISTING,
            selected_id=evaluation.candidate.opportunity_id,
        )


def test_create_new_rejects_candidate_with_uncertain_identity_even_if_similarity_is_high():
    source_id, evaluation = candidate_eval(MatchOutcome.UNCERTAIN_MATCH)
    with pytest.raises(InvariantViolation, match="decisively distinct"):
        create_decision(
            source_id,
            evaluation,
            outcome=SourceItemDeduplicationOutcome.CREATE_NEW,
            reasons=("all_retrieved_candidates_are_distinct",),
        )


def test_create_new_requires_a_no_match_rationale():
    source_id = new_entity_id()
    decision = SourceItemDeduplicationDecision.create(
        evaluation_key="d" * 64,
        source_item_id=source_id,
        source_item_version=1,
        validation_assessment_id=new_entity_id(),
        outcome=SourceItemDeduplicationOutcome.CREATE_NEW,
        candidates=(),
        strategy_version="precanonical-test-v1",
        evaluated_at=NOW,
        reasons=("no_existing_canonical_candidate_found",),
    )
    assert decision.outcome is SourceItemDeduplicationOutcome.CREATE_NEW


def test_ambiguous_and_review_required_require_reason_codes():
    source_id = new_entity_id()
    with pytest.raises(InvalidValueObject, match="stable reason codes"):
        SourceItemDeduplicationDecision.create(
            evaluation_key="e" * 64,
            source_item_id=source_id,
            source_item_version=1,
            validation_assessment_id=new_entity_id(),
            outcome=SourceItemDeduplicationOutcome.AMBIGUOUS,
            candidates=(),
            strategy_version="precanonical-test-v1",
            evaluated_at=NOW,
            reasons=(),
        )
