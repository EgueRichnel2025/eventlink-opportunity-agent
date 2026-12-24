"""Domain invariants for machine page observations and human review decisions."""

from datetime import UTC, datetime

import pytest

from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageReviewDecision,
    OpportunityPageVerification,
    PageInspectionStatus,
    PageReviewDecisionType,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 24, 17, 0, tzinfo=UTC)


def test_successful_inspection_is_unconfirmed_and_links_page_evidence() -> None:
    operator_source_id = new_entity_id()
    page_source_item_id = new_entity_id()

    verification = OpportunityPageVerification.create(
        opportunity_id=new_entity_id(),
        opportunity_version=2,
        requested_url="https://Funder.Example/apply",
        destination_host="FUNDER.EXAMPLE.",
        operator_source_id=operator_source_id,
        page_source_item_id=page_source_item_id,
        page_source_item_version=1,
        status=PageInspectionStatus.UNCONFIRMED,
        status_reason="FETCH_SUCCEEDED_REQUIRES_HUMAN_REVIEW",
        observed_at=NOW,
    )

    assert verification.status is PageInspectionStatus.UNCONFIRMED
    assert verification.destination_host == "funder.example"
    assert verification.requested_url == "https://funder.example/apply"
    assert verification.operator_source_id == operator_source_id
    assert verification.page_source_item_id == page_source_item_id


def test_unconfirmed_status_requires_persisted_page_evidence_and_operator() -> None:
    with pytest.raises(InvalidValueObject, match="requires its operator"):
        OpportunityPageVerification.create(
            opportunity_id=new_entity_id(),
            opportunity_version=1,
            requested_url="https://funder.example/apply",
            destination_host="funder.example",
            operator_source_id=None,
            page_source_item_id=None,
            page_source_item_version=None,
            status=PageInspectionStatus.UNCONFIRMED,
            status_reason="FETCH_SUCCEEDED_REQUIRES_HUMAN_REVIEW",
            observed_at=NOW,
        )


def test_ambiguous_status_cannot_select_a_source_operator() -> None:
    with pytest.raises(InvalidValueObject, match="cannot select a source ID"):
        OpportunityPageVerification.create(
            opportunity_id=new_entity_id(),
            opportunity_version=1,
            requested_url="https://funder.example/apply",
            destination_host="funder.example",
            operator_source_id=new_entity_id(),
            page_source_item_id=None,
            page_source_item_version=None,
            status=PageInspectionStatus.AMBIGUOUS,
            status_reason="MULTIPLE_APPROVED_OPERATOR_SOURCES",
            observed_at=NOW,
        )


def test_verification_host_must_match_url_exactly() -> None:
    with pytest.raises(InvalidValueObject, match="match its requested URL"):
        OpportunityPageVerification.create(
            opportunity_id=new_entity_id(),
            opportunity_version=1,
            requested_url="https://funder.example/apply",
            destination_host="other.example",
            operator_source_id=None,
            page_source_item_id=None,
            page_source_item_version=None,
            status=PageInspectionStatus.AMBIGUOUS,
            status_reason="NO_APPROVED_OPERATOR_SOURCE",
            observed_at=NOW,
        )


def test_confirmed_state_requires_an_explicit_human_decision_record() -> None:
    verification_id = new_entity_id()
    decision = OpportunityPageReviewDecision.create(
        verification_id=verification_id,
        decision=PageReviewDecisionType.CONFIRMED,
        reviewer_reference="owner:reviewer-17",
        rationale="The evidence matches the official programme page and its call details.",
        decided_at=NOW,
    )

    assert decision.verification_id == verification_id
    assert decision.decision is PageReviewDecisionType.CONFIRMED
    assert decision.reviewer_reference == "owner:reviewer-17"


def test_human_review_requires_actor_and_rationale() -> None:
    with pytest.raises(InvalidValueObject, match="actor reference"):
        OpportunityPageReviewDecision.create(
            verification_id=new_entity_id(),
            decision=PageReviewDecisionType.CONFIRMED,
            reviewer_reference=" ",
            rationale="A review was completed.",
            decided_at=NOW,
        )


@pytest.mark.parametrize(
    ("requested_url", "destination_host"),
    [
        ("https://bücher.example/apply", "xn--bcher-kva.example"),
        ("https://Funder.Example./apply", "funder.example"),
        ("https://[2001:db8::1]/apply", "2001:db8::1"),
    ],
)
def test_verification_normalizes_international_and_literal_hosts(
    requested_url: str,
    destination_host: str,
) -> None:
    verification = OpportunityPageVerification.create(
        opportunity_id=new_entity_id(),
        opportunity_version=1,
        requested_url=requested_url,
        destination_host=destination_host,
        operator_source_id=None,
        page_source_item_id=None,
        page_source_item_version=None,
        status=PageInspectionStatus.BLOCKED,
        status_reason="DESTINATION_HOST_IS_NOT_AN_APPROVABLE_PUBLIC_DNS_NAME",
        observed_at=NOW,
    )

    assert verification.destination_host == destination_host
