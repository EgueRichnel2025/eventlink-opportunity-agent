"""Tests for traceable opportunity assertions and epistemic status invariants."""

from datetime import UTC, datetime

import pytest

from opportunity_agent.domain.assertions import (
    AssertionStatus,
    Evidence,
    EvidenceLocator,
    EvidenceLocatorKind,
    OpportunityAssertion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 14, 14, 0, tzinfo=UTC)


def make_evidence(value: str, *, kind: EvidenceLocatorKind = EvidenceLocatorKind.TEXT_QUOTE):
    locator = EvidenceLocator(
        kind=kind,
        locator="paragraph:3",
        quote="Applications close on 15 January."
        if kind is EvidenceLocatorKind.TEXT_QUOTE
        else None,
    )
    return Evidence.capture(
        source_item_id=new_entity_id(),
        locator=locator,
        observed_value=value,
        at=NOW,
    )


def test_explicit_assertion_requires_and_preserves_source_evidence() -> None:
    evidence = make_evidence("15 January 2027")
    assertion = OpportunityAssertion.create(
        subject_id=new_entity_id(),
        predicate="application_deadline",
        status=AssertionStatus.EXPLICIT,
        value="  15 January 2027 ",
        evidence=(evidence,),
    )

    assert assertion.value == "15 January 2027"
    assert assertion.evidence == (evidence,)
    assert assertion.predicate == "application_deadline"


def test_inferred_assertion_requires_evidence_and_named_rule() -> None:
    assertion = OpportunityAssertion.create(
        subject_id=new_entity_id(),
        predicate="application_year",
        status=AssertionStatus.INFERRED,
        value="2027",
        evidence=(make_evidence("15 January"),),
        inference_rule="year_from_published_deadline_context",
    )

    assert assertion.status is AssertionStatus.INFERRED
    assert assertion.inference_rule == "year_from_published_deadline_context"


def test_missing_assertion_is_explicitly_empty() -> None:
    assertion = OpportunityAssertion.create(
        subject_id=new_entity_id(),
        predicate="funding_amount",
        status=AssertionStatus.MISSING,
    )

    assert assertion.value is None
    assert assertion.evidence == ()


def test_conflicting_assertion_requires_two_distinct_observations() -> None:
    first = make_evidence("15 January 2027")
    second = make_evidence("31 January 2027")
    assertion = OpportunityAssertion.create(
        subject_id=new_entity_id(),
        predicate="application_deadline",
        status=AssertionStatus.CONFLICTING,
        evidence=(first, second),
    )

    assert assertion.value is None
    assert {item.observed_value for item in assertion.evidence} == {
        "15 January 2027",
        "31 January 2027",
    }


@pytest.mark.parametrize(
    ("status", "value", "evidence", "rule"),
    [
        (AssertionStatus.EXPLICIT, None, (), None),
        (AssertionStatus.EXPLICIT, "15 January", (), None),
        (AssertionStatus.EXPLICIT, "15 January", (make_evidence("31 January"),), None),
        (AssertionStatus.INFERRED, "2027", (make_evidence("January"),), None),
        (AssertionStatus.MISSING, "unknown", (), None),
        (AssertionStatus.MISSING, None, (make_evidence("January"),), None),
        (AssertionStatus.CONFLICTING, "January", (make_evidence("January"),), None),
        (
            AssertionStatus.CONFLICTING,
            None,
            (make_evidence("January"), make_evidence("January")),
            None,
        ),
    ],
)
def test_assertion_rejects_inconsistent_status_payloads(status, value, evidence, rule) -> None:
    with pytest.raises(InvalidValueObject):
        OpportunityAssertion.create(
            subject_id=new_entity_id(),
            predicate="application_deadline",
            status=status,
            value=value,
            evidence=evidence,
            inference_rule=rule,
        )


def test_evidence_requires_timezone_aware_capture_time() -> None:
    with pytest.raises(InvalidValueObject):
        Evidence.capture(
            source_item_id=new_entity_id(),
            locator=EvidenceLocator(EvidenceLocatorKind.JSON_POINTER, "$.deadline"),
            observed_value="2027-01-15",
            at=datetime(2026, 12, 14),
        )


def test_text_quote_locator_requires_the_exact_quote() -> None:
    with pytest.raises(InvalidValueObject):
        EvidenceLocator(EvidenceLocatorKind.TEXT_QUOTE, "paragraph:2")
    with pytest.raises(InvalidValueObject):
        EvidenceLocator(EvidenceLocatorKind.DOM_SELECTOR, "  ")


def test_assertion_rejects_invalid_predicate_and_duplicate_evidence() -> None:
    evidence = make_evidence("15 January")
    with pytest.raises(InvalidValueObject):
        OpportunityAssertion.create(
            subject_id=new_entity_id(),
            predicate="Application Deadline",
            status=AssertionStatus.EXPLICIT,
            value="15 January",
            evidence=(evidence,),
        )
    with pytest.raises(InvalidValueObject):
        OpportunityAssertion.create(
            subject_id=new_entity_id(),
            predicate="application_deadline",
            status=AssertionStatus.EXPLICIT,
            value="15 January",
            evidence=(evidence, evidence),
        )
