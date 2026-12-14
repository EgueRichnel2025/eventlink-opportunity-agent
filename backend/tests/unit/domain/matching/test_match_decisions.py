"""Tests proving that match outcomes require decisive evidence, not score thresholds."""

from datetime import UTC, datetime
from math import nan

import pytest

from opportunity_agent.domain.matching import (
    DecisionAuthority,
    MatchBasis,
    MatchCriterion,
    MatchOutcome,
    OpportunityMatchDecision,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 14, 14, 30, tzinfo=UTC)


def make_basis(criterion: MatchCriterion) -> MatchBasis:
    return MatchBasis(
        criterion=criterion,
        assertion_ids=(new_entity_id(),),
        explanation=f"Verified criterion: {criterion.value}",
    )


def make_decision(
    outcome: MatchOutcome,
    *criteria: MatchCriterion,
    score: float | None = None,
) -> OpportunityMatchDecision:
    return OpportunityMatchDecision.create(
        opportunity_a_id=new_entity_id(),
        opportunity_b_id=new_entity_id(),
        outcome=outcome,
        basis=tuple(make_basis(item) for item in criteria),
        rationale="Recorded after evaluating source-backed identity assertions.",
        decided_by="rules:opportunity-match-v1",
        authority=DecisionAuthority.DETERMINISTIC_POLICY,
        at=NOW,
        cannot_link_constraints=(),
        similarity_score=score,
    )


def test_same_opportunity_requires_a_shared_trusted_identity_anchor() -> None:
    decision = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
        score=0.42,
    )

    assert decision.outcome is MatchOutcome.SAME_OPPORTUNITY
    assert decision.similarity_score == 0.42


def test_same_canonical_url_is_a_decisive_identity_anchor() -> None:
    decision = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        MatchCriterion.SAME_CANONICAL_EVENT_URL,
    )

    assert decision.outcome is MatchOutcome.SAME_OPPORTUNITY


def test_same_organizer_and_occurrence_window_are_required_together() -> None:
    decision = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        MatchCriterion.SAME_ORGANIZER_REFERENCE,
        MatchCriterion.SAME_OCCURRENCE_WINDOW,
    )

    assert decision.outcome is MatchOutcome.SAME_OPPORTUNITY

    with pytest.raises(InvariantViolation, match="shared trusted event identifier"):
        make_decision(
            MatchOutcome.SAME_OPPORTUNITY,
            MatchCriterion.SAME_ORGANIZER_REFERENCE,
        )


def test_high_similarity_score_cannot_create_a_same_opportunity_decision() -> None:
    with pytest.raises(InvariantViolation, match="shared trusted event identifier"):
        make_decision(
            MatchOutcome.SAME_OPPORTUNITY,
            MatchCriterion.INSUFFICIENT_TRUSTED_EVIDENCE,
            score=0.9999,
        )


@pytest.mark.parametrize(
    "criterion",
    [
        MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
        MatchCriterion.CONFLICTING_OCCURRENCE_IDENTIFIERS,
        MatchCriterion.EXPLICITLY_DISTINCT_DECLARATIONS,
    ],
)
def test_distinct_opportunity_requires_explicit_contradiction(criterion) -> None:
    decision = make_decision(MatchOutcome.DISTINCT_OPPORTUNITY, criterion)

    assert decision.outcome is MatchOutcome.DISTINCT_OPPORTUNITY


def test_similarity_score_cannot_override_same_identity_evidence() -> None:
    with pytest.raises(InvariantViolation, match="contradictory identity"):
        make_decision(
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.SAME_CANONICAL_EVENT_URL,
            MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
            score=0.01,
        )


def test_uncertain_match_preserves_weak_evidence_without_forcing_a_link() -> None:
    decision = make_decision(
        MatchOutcome.UNCERTAIN_MATCH,
        MatchCriterion.SAME_ORGANIZER_REFERENCE,
        score=0.91,
    )

    assert decision.outcome is MatchOutcome.UNCERTAIN_MATCH


def test_cannot_link_requires_an_explicit_blocking_reason() -> None:
    decision = make_decision(
        MatchOutcome.CANNOT_LINK,
        MatchCriterion.SOURCE_GOVERNANCE_BLOCKED,
    )

    assert decision.outcome is MatchOutcome.CANNOT_LINK

    with pytest.raises(InvariantViolation, match="unresolved identity"):
        make_decision(
            MatchOutcome.CANNOT_LINK,
            MatchCriterion.SAME_ORGANIZER_REFERENCE,
        )


def test_decision_canonicalizes_pair_order_and_preserves_audit_metadata() -> None:
    first = new_entity_id()
    second = new_entity_id()
    decision = OpportunityMatchDecision.create(
        opportunity_a_id=second,
        opportunity_b_id=first,
        outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=(make_basis(MatchCriterion.SAME_ORGANIZER_REFERENCE),),
        rationale="Identity is not sufficiently established.",
        decided_by="reviewer-17",
        authority=DecisionAuthority.HUMAN_REVIEW,
        at=NOW,
        cannot_link_constraints=(),
        similarity_score=0.8,
    )

    assert str(decision.opportunity_a_id) < str(decision.opportunity_b_id)
    assert decision.decided_by == "reviewer-17"
    assert decision.authority is DecisionAuthority.HUMAN_REVIEW


def test_decision_rejects_invalid_pairs_actor_timestamp_and_scores() -> None:
    same_id = new_entity_id()
    basis = (make_basis(MatchCriterion.SAME_CANONICAL_EVENT_URL),)
    with pytest.raises(InvalidValueObject):
        OpportunityMatchDecision.create(
            opportunity_a_id=same_id,
            opportunity_b_id=same_id,
            outcome=MatchOutcome.SAME_OPPORTUNITY,
            basis=basis,
            rationale="Same record",
            decided_by="rules",
            authority=DecisionAuthority.DETERMINISTIC_POLICY,
            at=NOW,
            cannot_link_constraints=(),
        )

    for score in (-0.01, 1.01, nan, True, 1e-19):
        with pytest.raises(InvalidValueObject):
            OpportunityMatchDecision.create(
                opportunity_a_id=new_entity_id(),
                opportunity_b_id=new_entity_id(),
                outcome=MatchOutcome.SAME_OPPORTUNITY,
                basis=basis,
                rationale="Shared canonical URL",
                decided_by="rules",
                authority=DecisionAuthority.DETERMINISTIC_POLICY,
                at=NOW,
                cannot_link_constraints=(),
                similarity_score=score,
            )

    with pytest.raises(InvalidValueObject):
        OpportunityMatchDecision.create(
            opportunity_a_id=new_entity_id(),
            opportunity_b_id=new_entity_id(),
            outcome=MatchOutcome.UNCERTAIN_MATCH,
            basis=(make_basis(MatchCriterion.SAME_ORGANIZER_REFERENCE),),
            rationale="   ",
            decided_by="reviewer",
            authority=DecisionAuthority.HUMAN_REVIEW,
            at=NOW,
            cannot_link_constraints=(),
        )
    with pytest.raises(InvalidValueObject):
        OpportunityMatchDecision.create(
            opportunity_a_id=new_entity_id(),
            opportunity_b_id=new_entity_id(),
            outcome=MatchOutcome.UNCERTAIN_MATCH,
            basis=(make_basis(MatchCriterion.SAME_ORGANIZER_REFERENCE),),
            rationale="Review required",
            decided_by="reviewer",
            authority=DecisionAuthority.HUMAN_REVIEW,
            at=datetime(2026, 12, 14, 14, 30),
            cannot_link_constraints=(),
        )


def test_match_basis_requires_assertion_references_and_description() -> None:
    with pytest.raises(InvalidValueObject):
        MatchBasis(MatchCriterion.SAME_CANONICAL_EVENT_URL, (), "shared URL")
    with pytest.raises(InvalidValueObject):
        MatchBasis(
            MatchCriterion.SAME_CANONICAL_EVENT_URL,
            (new_entity_id(),),
            "  ",
        )


def test_match_decision_rejects_empty_or_repeated_basis() -> None:
    ids = (new_entity_id(),)
    basis = MatchBasis(MatchCriterion.SAME_CANONICAL_EVENT_URL, ids, "Same canonical URL")
    with pytest.raises(InvariantViolation):
        make_decision(MatchOutcome.UNCERTAIN_MATCH)
    with pytest.raises(InvalidValueObject):
        OpportunityMatchDecision.create(
            opportunity_a_id=new_entity_id(),
            opportunity_b_id=new_entity_id(),
            outcome=MatchOutcome.UNCERTAIN_MATCH,
            basis=(basis, basis),
            rationale="Repeated evidence should not be duplicated.",
            decided_by="reviewer",
            authority=DecisionAuthority.HUMAN_REVIEW,
            at=NOW,
            cannot_link_constraints=(),
        )


def test_same_match_rejects_identity_evidence_from_blocked_governance_scope() -> None:
    with pytest.raises(InvariantViolation, match="shared trusted event identifier"):
        make_decision(
            MatchOutcome.SAME_OPPORTUNITY,
            MatchCriterion.SAME_CANONICAL_EVENT_URL,
            MatchCriterion.SOURCE_GOVERNANCE_BLOCKED,
        )


def test_distinct_match_rejects_contradictory_identity_evidence_from_blocked_scope() -> None:
    with pytest.raises(InvariantViolation, match="contradictory identity"):
        make_decision(
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
            MatchCriterion.SOURCE_GOVERNANCE_BLOCKED,
        )


def test_cannot_link_cannot_mix_unresolved_and_decisive_identity_evidence() -> None:
    with pytest.raises(InvariantViolation, match="without decisive"):
        make_decision(
            MatchOutcome.CANNOT_LINK,
            MatchCriterion.SOURCE_GOVERNANCE_BLOCKED,
            MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
        )
