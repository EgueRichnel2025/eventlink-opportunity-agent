"""Tests for durable, versioned identity-separation constraints."""

from datetime import UTC, datetime, timedelta

import pytest

from opportunity_agent.domain.matching import (
    CannotLinkConstraint,
    ConstraintStatus,
    DecisionAuthority,
    MatchBasis,
    MatchCriterion,
    MatchOutcome,
    OpportunityMatchDecision,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)


def make_basis(criterion: MatchCriterion) -> MatchBasis:
    return MatchBasis(
        criterion=criterion,
        assertion_ids=(new_entity_id(),),
        explanation=f"Verified criterion: {criterion.value}",
    )


def make_decision(
    outcome: MatchOutcome,
    first: object | None = None,
    second: object | None = None,
    *,
    criterion: MatchCriterion,
    at: datetime = NOW,
    cannot_link_constraints: tuple[CannotLinkConstraint, ...] = (),
) -> OpportunityMatchDecision:
    first_id = first or new_entity_id()
    second_id = second or new_entity_id()
    return OpportunityMatchDecision.create(
        opportunity_a_id=first_id,  # type: ignore[arg-type]
        opportunity_b_id=second_id,  # type: ignore[arg-type]
        outcome=outcome,
        basis=(make_basis(criterion),),
        rationale="Decision based on source-backed identity assertions.",
        decided_by="reviewer-17",
        authority=DecisionAuthority.HUMAN_REVIEW,
        at=at,
        cannot_link_constraints=cannot_link_constraints,
    )


def make_active_constraint(
    first: object | None = None,
    second: object | None = None,
) -> CannotLinkConstraint:
    decision = make_decision(
        MatchOutcome.DISTINCT_OPPORTUNITY,
        first,
        second,
        criterion=MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
    )
    return CannotLinkConstraint.from_decision(
        decision,
        rationale="The trusted event identifiers identify different real-world events.",
    )


def test_durable_constraint_can_only_be_created_from_distinct_decision() -> None:
    first = new_entity_id()
    second = new_entity_id()
    decision = make_decision(
        MatchOutcome.DISTINCT_OPPORTUNITY,
        first,
        second,
        criterion=MatchCriterion.CONFLICTING_OCCURRENCE_IDENTIFIERS,
    )
    constraint = CannotLinkConstraint.from_decision(
        decision,
        rationale="Different occurrence identifiers prove distinct events.",
    )

    assert constraint.status is ConstraintStatus.ACTIVE
    assert constraint.is_active
    assert constraint.version == 1
    assert constraint.source_decision_id == decision.decision_id
    assert constraint.applies_to(first, second)
    assert constraint.applies_to(second, first)


@pytest.mark.parametrize(
    "outcome,criterion",
    [
        (MatchOutcome.SAME_OPPORTUNITY, MatchCriterion.SAME_CANONICAL_EVENT_URL),
        (MatchOutcome.UNCERTAIN_MATCH, MatchCriterion.SAME_ORGANIZER_REFERENCE),
        (MatchOutcome.CANNOT_LINK, MatchCriterion.SOURCE_GOVERNANCE_BLOCKED),
    ],
)
def test_temporary_or_same_decisions_cannot_become_durable_constraints(
    outcome: MatchOutcome,
    criterion: MatchCriterion,
) -> None:
    decision = make_decision(outcome, criterion=criterion)

    with pytest.raises(InvariantViolation, match="DISTINCT_OPPORTUNITY"):
        CannotLinkConstraint.from_decision(
            decision,
            rationale="Attempted durable separation.",
        )


def test_active_constraint_matches_only_its_exact_unordered_pair() -> None:
    first = new_entity_id()
    second = new_entity_id()
    constraint = make_active_constraint(first, second)

    assert constraint.applies_to(first, second)
    assert constraint.applies_to(second, first)
    assert not constraint.applies_to(first, first)
    assert not constraint.applies_to(first, new_entity_id())


def test_release_creates_a_new_revision_and_preserves_constraint_identity() -> None:
    first = new_entity_id()
    second = new_entity_id()
    current = make_active_constraint(first, second)
    reevaluation = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        second,
        first,
        criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
        at=NOW + timedelta(hours=1),
    )
    released = CannotLinkConstraint.release(
        current,
        reevaluation=reevaluation,
        rationale="New trusted source establishes a shared event identity.",
        at=NOW + timedelta(hours=2),
    )

    assert released.constraint_id == current.constraint_id
    assert released.revision_id != current.revision_id
    assert released.previous_revision_id == current.revision_id
    assert released.version == current.version + 1
    assert released.status is ConstraintStatus.RELEASED
    assert not released.is_active
    assert not released.applies_to(first, second)
    assert current.is_active


def test_release_rejects_inactive_constraint_and_wrong_pair() -> None:
    current = make_active_constraint()
    reevaluation = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        current.opportunity_a_id,
        current.opportunity_b_id,
        criterion=MatchCriterion.SAME_CANONICAL_EVENT_URL,
        at=NOW + timedelta(hours=1),
    )
    released = CannotLinkConstraint.release(
        current,
        reevaluation=reevaluation,
        rationale="Identity was re-established.",
        at=NOW + timedelta(hours=2),
    )
    with pytest.raises(InvariantViolation, match="Only an active"):
        CannotLinkConstraint.release(
            released,
            reevaluation=reevaluation,
            rationale="Second release is not permitted.",
            at=NOW + timedelta(hours=3),
        )

    wrong_pair = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
        at=NOW + timedelta(hours=1),
    )
    with pytest.raises(InvariantViolation, match="exact constrained opportunity pair"):
        CannotLinkConstraint.release(
            current,
            reevaluation=wrong_pair,
            rationale="Wrong pair.",
            at=NOW + timedelta(hours=2),
        )


def test_release_requires_same_identity_reevaluation() -> None:
    current = make_active_constraint()
    uncertain = make_decision(
        MatchOutcome.UNCERTAIN_MATCH,
        current.opportunity_a_id,
        current.opportunity_b_id,
        criterion=MatchCriterion.SAME_ORGANIZER_REFERENCE,
        at=NOW + timedelta(hours=1),
    )

    with pytest.raises(InvariantViolation, match="SAME_OPPORTUNITY"):
        CannotLinkConstraint.release(
            current,
            reevaluation=uncertain,
            rationale="Not decisive.",
            at=NOW + timedelta(hours=2),
        )


def test_release_timestamp_must_follow_current_constraint_and_reevaluation() -> None:
    current = make_active_constraint()
    reevaluation_at = NOW + timedelta(hours=2)
    reevaluation = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        current.opportunity_a_id,
        current.opportunity_b_id,
        criterion=MatchCriterion.SAME_CANONICAL_EVENT_URL,
        at=reevaluation_at,
    )

    with pytest.raises(InvalidValueObject, match="cannot precede its re-evaluation"):
        CannotLinkConstraint.release(
            current,
            reevaluation=reevaluation,
            rationale="Clock/order mismatch.",
            at=NOW + timedelta(hours=1),
        )
    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        CannotLinkConstraint.release(
            current,
            reevaluation=reevaluation,
            rationale="Naive timestamp.",
            at=datetime(2026, 12, 14, 18, 0),
        )


def test_constraint_rejects_invalid_revision_status_pair_and_rationale() -> None:
    current = make_active_constraint()
    values = {
        "constraint_id": current.constraint_id,
        "revision_id": new_entity_id(),
        "opportunity_a_id": current.opportunity_a_id,
        "opportunity_b_id": current.opportunity_b_id,
        "version": 1,
        "status": ConstraintStatus.ACTIVE,
        "source_decision_id": current.source_decision_id,
        "rationale": "A valid reason.",
        "recorded_at": NOW,
    }

    with pytest.raises(InvalidValueObject):
        CannotLinkConstraint(**{**values, "version": True})
    with pytest.raises(InvalidValueObject):
        CannotLinkConstraint(**{**values, "opportunity_b_id": current.opportunity_a_id})
    with pytest.raises(InvalidValueObject):
        CannotLinkConstraint(**{**values, "rationale": " "})
    with pytest.raises(InvalidValueObject):
        CannotLinkConstraint(**{**values, "recorded_at": datetime(2026, 12, 14, 15, 0)})
    with pytest.raises(InvariantViolation, match="cannot have a predecessor"):
        CannotLinkConstraint(**{**values, "previous_revision_id": new_entity_id()})
    with pytest.raises(InvariantViolation, match="must identify its prior revision"):
        CannotLinkConstraint(**{**values, "version": 2})


def test_active_constraint_blocks_future_same_opportunity_decision() -> None:
    first = new_entity_id()
    second = new_entity_id()
    constraint = CannotLinkConstraint.from_decision(
        make_decision(
            MatchOutcome.DISTINCT_OPPORTUNITY,
            first,
            second,
            criterion=MatchCriterion.EXPLICITLY_DISTINCT_DECLARATIONS,
        ),
        rationale="Explicit evidence establishes separate programme editions.",
    )

    with pytest.raises(InvariantViolation, match="active pair-specific"):
        make_decision(
            MatchOutcome.SAME_OPPORTUNITY,
            first,
            second,
            criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
            cannot_link_constraints=(constraint,),
        )

    with pytest.raises(InvariantViolation, match="active pair-specific"):
        make_decision(
            MatchOutcome.SAME_OPPORTUNITY,
            second,
            first,
            criterion=MatchCriterion.SAME_CANONICAL_EVENT_URL,
            cannot_link_constraints=(constraint,),
        )


def test_released_constraint_no_longer_blocks_same_opportunity_decision() -> None:
    first = new_entity_id()
    second = new_entity_id()
    current = CannotLinkConstraint.from_decision(
        make_decision(
            MatchOutcome.DISTINCT_OPPORTUNITY,
            first,
            second,
            criterion=MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
        ),
        rationale="Initially distinct official references.",
    )
    reevaluation = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        first,
        second,
        criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
        at=NOW + timedelta(days=5),
    )
    released = CannotLinkConstraint.release(
        current,
        reevaluation=reevaluation,
        rationale="An updated official registry resolves the identifier conflict.",
        at=NOW + timedelta(days=5),
    )

    allowed = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        second,
        first,
        criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
        at=NOW + timedelta(days=6),
        cannot_link_constraints=(released,),
    )

    assert allowed.outcome is MatchOutcome.SAME_OPPORTUNITY
