"""Tests for evidence-bound extracted assertions and field assessments."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from opportunity_agent.domain.assertions import (
    AssertionStatus,
    Evidence,
    EvidenceLocator,
    EvidenceLocatorKind,
    ExtractedAssertion,
    FieldAssertionAssessment,
    SourceFieldAssessment,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 14, 14, 0, tzinfo=UTC)


def make_evidence(
    source_item_id=None,
    *,
    version: int = 1,
    value: str = "Applications close on 15 January.",
    kind: EvidenceLocatorKind = EvidenceLocatorKind.TEXT_QUOTE,
) -> Evidence:
    item_id = source_item_id or new_entity_id()
    locator = EvidenceLocator(
        kind=kind,
        locator="paragraph:3",
        quote=value if kind is EvidenceLocatorKind.TEXT_QUOTE else None,
    )
    return Evidence.capture(
        source_item_id=item_id,
        source_item_version=version,
        locator=locator,
        observed_value=value,
        at=NOW,
    )


def make_assertion(
    *,
    source_item_id=None,
    version: int = 1,
    field_path: str = "application.deadline",
    value: str = "2027-01-15",
    status: AssertionStatus = AssertionStatus.EXPLICIT,
    evidence: tuple[Evidence, ...] | None = None,
    inference_rule: str | None = None,
) -> ExtractedAssertion:
    item_id = source_item_id or new_entity_id()
    references = evidence or (make_evidence(item_id, version=version),)
    return ExtractedAssertion.create(
        source_item_id=item_id,
        source_item_version=version,
        field_path=field_path,
        value=value,
        status=status,
        evidence=references,
        confidence=Decimal("0.99"),
        analyzer_version="extractor-1.0",
        prompt_version="opportunity-fields-v2",
        schema_version="assertions-v1",
        extracted_at=NOW,
        inference_rule=inference_rule,
    )


def test_evidence_is_bound_to_a_positive_source_version() -> None:
    source_item_id = new_entity_id()
    evidence = make_evidence(source_item_id, version=2)

    assert evidence.source_item_version == 2
    assert evidence.source_item_id == source_item_id

    with pytest.raises(InvalidValueObject):
        Evidence.capture(
            source_item_id=source_item_id,
            source_item_version=0,
            locator=EvidenceLocator(EvidenceLocatorKind.JSON_POINTER, "$.deadline"),
            observed_value="2027-01-15",
            at=NOW,
        )


def test_evidence_requires_localizable_observation_and_aware_time() -> None:
    source_item_id = new_entity_id()
    with pytest.raises(InvalidValueObject):
        Evidence.capture(
            source_item_id=source_item_id,
            source_item_version=1,
            locator=EvidenceLocator(EvidenceLocatorKind.JSON_POINTER, "$.deadline"),
            observed_value=" ",
            at=NOW,
        )
    with pytest.raises(InvalidValueObject):
        Evidence.capture(
            source_item_id=source_item_id,
            source_item_version=1,
            locator=EvidenceLocator(EvidenceLocatorKind.JSON_POINTER, "$.deadline"),
            observed_value="2027-01-15",
            at=datetime(2026, 12, 14, 14, 0),
        )
    with pytest.raises(InvalidValueObject):
        EvidenceLocator(EvidenceLocatorKind.TEXT_QUOTE, "paragraph:2")


def test_explicit_extracted_assertion_requires_same_source_version_evidence() -> None:
    source_item_id = new_entity_id()
    evidence = make_evidence(source_item_id, version=2)
    assertion = make_assertion(source_item_id=source_item_id, version=2, evidence=(evidence,))

    assert assertion.status is AssertionStatus.EXPLICIT
    assert assertion.source_item_version == 2
    assert assertion.evidence == (evidence,)

    wrong_source = make_evidence(new_entity_id(), version=2)
    with pytest.raises(InvariantViolation, match="same source item and version"):
        make_assertion(source_item_id=source_item_id, version=2, evidence=(wrong_source,))

    wrong_version = make_evidence(source_item_id, version=1)
    with pytest.raises(InvariantViolation, match="same source item and version"):
        make_assertion(source_item_id=source_item_id, version=2, evidence=(wrong_version,))


def test_inferred_assertion_requires_a_named_rule_and_evidence() -> None:
    assertion = make_assertion(
        status=AssertionStatus.INFERRED,
        inference_rule="year_from_publication_context",
        value="2027",
    )

    assert assertion.status is AssertionStatus.INFERRED
    assert assertion.inference_rule == "year_from_publication_context"

    with pytest.raises(InvalidValueObject):
        make_assertion(status=AssertionStatus.INFERRED, inference_rule=None)


def test_extracted_assertion_validates_confidence_paths_and_metadata() -> None:
    with pytest.raises(InvalidValueObject):
        make_assertion(field_path="../private")

    source_item_id = new_entity_id()
    evidence = (make_evidence(source_item_id),)
    with pytest.raises(InvalidValueObject):
        ExtractedAssertion.create(
            source_item_id=source_item_id,
            source_item_version=1,
            field_path="application.deadline",
            value="2027-01-15",
            status=AssertionStatus.EXPLICIT,
            evidence=evidence,
            confidence=Decimal("NaN"),
            analyzer_version="v1",
            prompt_version="p1",
            schema_version="s1",
            extracted_at=NOW,
        )
    with pytest.raises(InvalidValueObject):
        ExtractedAssertion.create(
            source_item_id=source_item_id,
            source_item_version=1,
            field_path="application.deadline",
            value="2027-01-15",
            status=AssertionStatus.EXPLICIT,
            evidence=evidence,
            confidence=Decimal("1.1"),
            analyzer_version="v1",
            prompt_version="p1",
            schema_version="s1",
            extracted_at=NOW,
        )
    with pytest.raises(InvalidValueObject):
        make_assertion(value=" ")


def test_missing_field_is_explicitly_empty_and_explained() -> None:
    missing = FieldAssertionAssessment(
        field_path="funding.amount",
        status=AssertionStatus.MISSING,
        reason="not_found_in_source",
    )

    assert missing.value is None
    with pytest.raises(InvalidValueObject):
        FieldAssertionAssessment(
            field_path="funding.amount",
            status=AssertionStatus.MISSING,
        )
    with pytest.raises(InvariantViolation):
        FieldAssertionAssessment(
            field_path="funding.amount",
            status=AssertionStatus.MISSING,
            assertions=(make_assertion(),),
            reason="not_found_in_source",
        )


def test_field_assessment_requires_matching_assertion_field_path_and_status() -> None:
    assertion = make_assertion()
    explicit = FieldAssertionAssessment(
        field_path="application.deadline",
        status=AssertionStatus.EXPLICIT,
        assertions=(assertion,),
    )
    assert explicit.value == "2027-01-15"

    with pytest.raises(InvariantViolation):
        FieldAssertionAssessment(
            field_path="funding.amount",
            status=AssertionStatus.EXPLICIT,
            assertions=(assertion,),
        )
    with pytest.raises(InvariantViolation):
        FieldAssertionAssessment(
            field_path="application.deadline",
            status=AssertionStatus.INFERRED,
            assertions=(assertion,),
        )


def test_conflicting_field_assessment_requires_distinct_values() -> None:
    first = make_assertion(value="2027-01-15")
    second = make_assertion(value="2027-01-31")
    conflict = FieldAssertionAssessment(
        field_path="application.deadline",
        status=AssertionStatus.CONFLICTING,
        assertions=(first, second),
    )

    assert conflict.value is None
    with pytest.raises(InvariantViolation):
        FieldAssertionAssessment(
            field_path="application.deadline",
            status=AssertionStatus.CONFLICTING,
            assertions=(first,),
        )
    with pytest.raises(InvariantViolation):
        FieldAssertionAssessment(
            field_path="application.deadline",
            status=AssertionStatus.CONFLICTING,
            assertions=(first, make_assertion(value="2027-01-15")),
        )


def test_evidence_rejects_untyped_locators_and_boolean_versions() -> None:
    with pytest.raises(InvalidValueObject):
        Evidence.capture(
            source_item_id=new_entity_id(),
            source_item_version=True,  # type: ignore[arg-type]
            locator=EvidenceLocator(EvidenceLocatorKind.JSON_POINTER, "$.deadline"),
            observed_value="2027-01-15",
            at=NOW,
        )
    with pytest.raises(InvalidValueObject):
        Evidence.capture(
            source_item_id=new_entity_id(),
            source_item_version=1,
            locator="$.deadline",  # type: ignore[arg-type]
            observed_value="2027-01-15",
            at=NOW,
        )


def test_evidence_locator_requires_a_declared_kind_and_nonblank_locator() -> None:
    with pytest.raises(InvalidValueObject):
        EvidenceLocator("json_pointer", "$.deadline")  # type: ignore[arg-type]
    with pytest.raises(InvalidValueObject):
        EvidenceLocator(EvidenceLocatorKind.JSON_POINTER, "  ")
    with pytest.raises(InvalidValueObject):
        EvidenceLocator(EvidenceLocatorKind.TEXT_QUOTE, "paragraph:3", quote="  ")


def test_extracted_assertion_rejects_empty_invalid_and_duplicate_evidence() -> None:
    source_item_id = new_entity_id()
    evidence = make_evidence(source_item_id)
    with pytest.raises(InvariantViolation, match="at least one evidence"):
        ExtractedAssertion.create(
            source_item_id=source_item_id,
            source_item_version=1,
            field_path="application.deadline",
            value="2027-01-15",
            status=AssertionStatus.EXPLICIT,
            evidence=(),
            confidence=Decimal("0.9"),
            analyzer_version="v1",
            prompt_version="p1",
            schema_version="s1",
            extracted_at=NOW,
        )
    with pytest.raises(InvalidValueObject, match="Evidence records"):
        ExtractedAssertion.create(
            source_item_id=source_item_id,
            source_item_version=1,
            field_path="application.deadline",
            value="2027-01-15",
            status=AssertionStatus.EXPLICIT,
            evidence=(None,),  # type: ignore[arg-type]
            confidence=Decimal("0.9"),
            analyzer_version="v1",
            prompt_version="p1",
            schema_version="s1",
            extracted_at=NOW,
        )
    with pytest.raises(InvariantViolation, match="cannot repeat"):
        make_assertion(source_item_id=source_item_id, evidence=(evidence, evidence))


def test_extracted_assertion_rejects_invalid_version_status_and_inference_metadata() -> None:
    source_item_id = new_entity_id()
    evidence = (make_evidence(source_item_id),)
    for invalid_version in (0, True):
        with pytest.raises(InvalidValueObject):
            ExtractedAssertion.create(
                source_item_id=source_item_id,
                source_item_version=invalid_version,  # type: ignore[arg-type]
                field_path="application.deadline",
                value="2027-01-15",
                status=AssertionStatus.EXPLICIT,
                evidence=evidence,
                confidence=Decimal("0.9"),
                analyzer_version="v1",
                prompt_version="p1",
                schema_version="s1",
                extracted_at=NOW,
            )
    with pytest.raises(InvalidValueObject):
        ExtractedAssertion.create(
            source_item_id=source_item_id,
            source_item_version=1,
            field_path="application.deadline",
            value="2027-01-15",
            status="explicit",  # type: ignore[arg-type]
            evidence=evidence,
            confidence=Decimal("0.9"),
            analyzer_version="v1",
            prompt_version="p1",
            schema_version="s1",
            extracted_at=NOW,
        )
    with pytest.raises(InvalidValueObject):
        make_assertion(status=AssertionStatus.MISSING)
    with pytest.raises(InvariantViolation, match="cannot declare an inference rule"):
        make_assertion(inference_rule="not_allowed_for_explicit")
    with pytest.raises(InvalidValueObject, match="named inference rule"):
        make_assertion(status=AssertionStatus.INFERRED, inference_rule="  ")


def test_extracted_assertion_rejects_blank_analysis_metadata_and_naive_date_values() -> None:
    for field_name in ("analyzer_version", "prompt_version", "schema_version"):
        values = {
            "analyzer_version": "v1",
            "prompt_version": "p1",
            "schema_version": "s1",
        }
        values[field_name] = " "
        item_id = new_entity_id()
        with pytest.raises(InvalidValueObject, match=f"{field_name} must not be blank"):
            ExtractedAssertion.create(
                source_item_id=item_id,
                source_item_version=1,
                field_path="application.deadline",
                value="2027-01-15",
                status=AssertionStatus.EXPLICIT,
                evidence=(make_evidence(item_id),),
                confidence=Decimal("0.9"),
                analyzer_version=values["analyzer_version"],
                prompt_version=values["prompt_version"],
                schema_version=values["schema_version"],
                extracted_at=NOW,
            )

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        make_assertion(value=datetime(2027, 1, 15))


def test_supported_normalized_value_shapes_are_accepted() -> None:
    values = (
        42,
        True,
        Decimal("1250.50"),
        date(2027, 1, 15),
        datetime(2027, 1, 15, 12, 0, tzinfo=UTC),
        ("Benin", "Togo"),
    )
    for value in values:
        assertion = make_assertion(value=value)  # type: ignore[arg-type]
        assert assertion.value == value

    for invalid_value in ((), ("Benin", " "), 1.25, None):
        with pytest.raises(InvalidValueObject):
            make_assertion(value=invalid_value)  # type: ignore[arg-type]


def test_field_assessment_rejects_untyped_duplicate_or_empty_present_assertions() -> None:
    assertion = make_assertion()
    with pytest.raises(InvalidValueObject):
        FieldAssertionAssessment(
            field_path="application.deadline",
            status="explicit",  # type: ignore[arg-type]
            assertions=(assertion,),
        )
    with pytest.raises(InvalidValueObject):
        FieldAssertionAssessment(
            field_path="application.deadline",
            status=AssertionStatus.EXPLICIT,
            assertions=(None,),  # type: ignore[arg-type]
        )
    with pytest.raises(InvariantViolation, match="more than once"):
        FieldAssertionAssessment(
            field_path="application.deadline",
            status=AssertionStatus.EXPLICIT,
            assertions=(assertion, assertion),
        )
    with pytest.raises(InvariantViolation, match="at least one extracted assertion"):
        FieldAssertionAssessment(
            field_path="application.deadline",
            status=AssertionStatus.EXPLICIT,
        )


def test_field_assessment_requires_two_distinct_assertions_for_conflict() -> None:
    with pytest.raises(InvariantViolation, match="at least two distinct values"):
        FieldAssertionAssessment(
            field_path="application.deadline",
            status=AssertionStatus.CONFLICTING,
        )


def test_missing_assessment_rejects_blank_reason() -> None:
    with pytest.raises(InvalidValueObject, match="explicit reason"):
        FieldAssertionAssessment(
            field_path="funding.amount",
            status=AssertionStatus.MISSING,
            reason="  ",
        )


def test_source_field_assessment_binds_outcome_to_exact_extraction_batch() -> None:
    assertion = make_assertion()
    outcome = FieldAssertionAssessment(
        field_path=assertion.field_path,
        status=assertion.status,
        assertions=(assertion,),
    )
    versioned = SourceFieldAssessment(
        source_item_id=assertion.source_item_id,
        source_item_version=assertion.source_item_version,
        analyzer_version=assertion.analyzer_version,
        prompt_version=assertion.prompt_version,
        schema_version=assertion.schema_version,
        assessed_at=NOW,
        assessment=outcome,
    )

    assert versioned.assessment == outcome

    with pytest.raises(InvariantViolation, match="exact assessed source and extraction batch"):
        SourceFieldAssessment(
            source_item_id=assertion.source_item_id,
            source_item_version=assertion.source_item_version,
            analyzer_version=assertion.analyzer_version,
            prompt_version="different-prompt-version",
            schema_version=assertion.schema_version,
            assessed_at=NOW,
            assessment=outcome,
        )
