"""Tests for retrieval candidates separated from identity decisions."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from opportunity_agent.domain.matching import (
    CandidateRetrievalMethod,
    DecisionAuthority,
    MatchBasis,
    MatchCandidate,
    MatchCriterion,
    MatchOutcome,
    OpportunityMatchDecision,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 14, 17, 0, tzinfo=UTC)


def make_candidate(**overrides: object) -> MatchCandidate:
    values: dict[str, object] = {
        "source_item_id": new_entity_id(),
        "source_item_version": 2,
        "opportunity_id": new_entity_id(),
        "opportunity_version": OpportunityVersion(3),
        "retrieval_methods": frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        "retrieval_version": "candidate-retrieval-v1",
        "retrieved_at": NOW,
        "retrieval_score": Decimal("0.91"),
    }
    values.update(overrides)
    return MatchCandidate(**values)  # type: ignore[arg-type]


def test_candidate_preserves_both_entity_versions_and_retrieval_signals() -> None:
    candidate = make_candidate()

    assert candidate.source_item_version == 2
    assert candidate.opportunity_version == OpportunityVersion(3)
    assert candidate.retrieval_methods == frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY})
    assert candidate.retrieval_score == Decimal("0.91")


def test_candidate_identity_key_is_version_scoped_and_stable() -> None:
    candidate = make_candidate()
    same_pair = make_candidate(
        source_item_id=candidate.source_item_id,
        source_item_version=candidate.source_item_version,
        opportunity_id=candidate.opportunity_id,
        opportunity_version=candidate.opportunity_version,
        retrieval_methods=frozenset({CandidateRetrievalMethod.FULL_TEXT_SEARCH}),
        retrieval_score=Decimal("0.5"),
    )
    new_source_version = make_candidate(
        source_item_id=candidate.source_item_id,
        source_item_version=candidate.source_item_version + 1,
        opportunity_id=candidate.opportunity_id,
        opportunity_version=candidate.opportunity_version,
    )

    assert candidate.identity_key == same_pair.identity_key
    assert candidate.identity_key != new_source_version.identity_key


def test_candidate_is_current_only_for_the_versions_used_during_retrieval() -> None:
    candidate = make_candidate()

    assert candidate.is_current(
        current_source_item_version=2,
        current_opportunity_version=OpportunityVersion(3),
    )
    assert not candidate.is_current(
        current_source_item_version=3,
        current_opportunity_version=OpportunityVersion(3),
    )
    assert not candidate.is_current(
        current_source_item_version=2,
        current_opportunity_version=OpportunityVersion(4),
    )


def test_candidate_does_not_create_or_imply_a_match_decision() -> None:
    candidate = make_candidate(retrieval_score=Decimal("0.9999"))

    assert not hasattr(candidate, "outcome")
    assert not hasattr(candidate, "decision_id")

    # Even a high retrieval score is not an accepted identity decision.
    with pytest.raises(InvariantViolation, match="shared trusted event identifier"):
        OpportunityMatchDecision.create(
            opportunity_a_id=candidate.opportunity_id,
            opportunity_b_id=new_entity_id(),
            outcome=MatchOutcome.SAME_OPPORTUNITY,
            basis=(
                MatchBasis(
                    criterion=MatchCriterion.SAME_ORGANIZER_REFERENCE,
                    assertion_ids=(new_entity_id(),),
                    explanation="Organizer similarity is a candidate retrieval signal only.",
                ),
            ),
            rationale="A high candidate score is not identity evidence.",
            decided_by="rules",
            authority=DecisionAuthority.DETERMINISTIC_POLICY,
            at=NOW,
            cannot_link_constraints=(),
            similarity_score=float(candidate.retrieval_score),
        )


def test_candidate_requires_a_nonempty_declared_retrieval_method() -> None:
    with pytest.raises(InvalidValueObject, match="at least one retrieval method"):
        make_candidate(retrieval_methods=frozenset())
    with pytest.raises(InvalidValueObject, match="declared enum values"):
        make_candidate(retrieval_methods=frozenset({"trigram_similarity"}))


def test_candidate_validates_versions_query_metadata_and_timestamp() -> None:
    with pytest.raises(InvalidValueObject, match="source item version"):
        make_candidate(source_item_version=True)
    with pytest.raises(InvalidValueObject, match="OpportunityVersion"):
        make_candidate(opportunity_version=3)
    with pytest.raises(InvalidValueObject, match="retrieval version"):
        make_candidate(retrieval_version=" ")
    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        make_candidate(retrieved_at=datetime(2026, 12, 14, 17, 0))


def test_candidate_score_is_metadata_with_bounded_numeric_representation() -> None:
    with pytest.raises(InvalidValueObject, match="finite Decimal"):
        make_candidate(retrieval_score=Decimal("NaN"))
    with pytest.raises(InvalidValueObject, match="between zero and one"):
        make_candidate(retrieval_score=Decimal("1.01"))
    with pytest.raises(InvalidValueObject, match="18 decimal places"):
        make_candidate(retrieval_score=Decimal("0.1234567890123456789"))
    assert make_candidate(retrieval_score=Decimal("0.12345678901234567800")).retrieval_score == (
        Decimal("0.12345678901234567800")
    )
    with pytest.raises(InvalidValueObject, match="scored text-retrieval"):
        make_candidate(
            retrieval_methods=frozenset({CandidateRetrievalMethod.CANONICAL_URL}),
            retrieval_score=Decimal("0.9"),
        )


def test_exact_identity_candidates_can_have_no_numeric_score() -> None:
    candidate = make_candidate(
        retrieval_methods=frozenset(
            {
                CandidateRetrievalMethod.EXACT_EXTERNAL_IDENTIFIER,
                CandidateRetrievalMethod.CANONICAL_URL,
            }
        ),
        retrieval_score=None,
    )

    assert candidate.retrieval_score is None
