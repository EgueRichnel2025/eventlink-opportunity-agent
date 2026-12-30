"""Deterministic opportunity evidence-assessment policy tests."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from opportunity_agent.domain.assertions.entities.evidence import Evidence
from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    ExtractedAssertion,
    FieldAssertionAssessment,
)
from opportunity_agent.domain.assertions.entities.source_field_assessment import (
    SourceFieldAssessment,
)
from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.assertions.value_objects.evidence_locator import (
    EvidenceLocator,
    EvidenceLocatorKind,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.validation import (
    OpportunityValidationAssessment,
    OpportunityValidationPolicy,
    OpportunityValidationProfileRevision,
    OpportunityValidationRuleSet,
    OpportunityValidationStatus,
)

_NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)


def _source_field(
    field_path: str,
    *,
    value: str | None = None,
    status: AssertionStatus = AssertionStatus.EXPLICIT,
    source_item_id: EntityId | None = None,
    version: int = 1,
) -> SourceFieldAssessment:
    item_id = source_item_id or new_entity_id()
    if status is AssertionStatus.MISSING:
        assessment = FieldAssertionAssessment(
            field_path=field_path,
            status=status,
            reason="not published by source",
        )
    else:
        evidence = Evidence.capture(
            source_item_id=item_id,
            source_item_version=version,
            locator=EvidenceLocator(
                kind=EvidenceLocatorKind.JSON_POINTER,
                locator=f"/{field_path.replace('.', '/')}",
            ),
            observed_value=value or "explicit value",
            at=_NOW,
        )
        assertion = ExtractedAssertion.create(
            source_item_id=item_id,
            source_item_version=version,
            field_path=field_path,
            value=value or "explicit value",
            status=status,
            evidence=(evidence,),
            confidence=Decimal("0.99"),
            analyzer_version="test-analyzer-v1",
            prompt_version="test-prompt-v1",
            schema_version="test-schema-v1",
            extracted_at=_NOW,
            inference_rule="test-rule-v1" if status is AssertionStatus.INFERRED else None,
        )
        assessment = FieldAssertionAssessment(
            field_path=field_path,
            status=status,
            assertions=(assertion,),
        )
    return SourceFieldAssessment(
        source_item_id=item_id,
        source_item_version=version,
        analyzer_version="test-analyzer-v1",
        prompt_version="test-prompt-v1",
        schema_version="test-schema-v1",
        assessed_at=_NOW,
        assessment=assessment,
    )


def _evaluate(
    assessments: tuple[SourceFieldAssessment, ...],
    *,
    required: tuple[str, ...] = ("opportunity.title", "application.deadline"),
    critical: tuple[str, ...] = ("opportunity.title",),
    authoritative: frozenset[EntityId] | None = None,
    authoritative_by_field: dict[str, frozenset[EntityId]] | None = None,
    category: str = "research_funding",
) -> OpportunityValidationAssessment:
    authorities = authoritative_by_field or {}
    if authoritative is not None:
        authorities = {field: authoritative for field in required}
    rule_set = OpportunityValidationRuleSet(
        category=category,
        version="test-rules-v1",
        required_fields=required,
        critical_fields=critical,
    )
    return OpportunityValidationPolicy.evaluate(
        opportunity_id=new_entity_id(),
        opportunity_version=3,
        source_assessments=assessments,
        rule_set=rule_set,
        authoritative_source_item_ids_by_field=authorities,
        evaluated_at=_NOW,
    )


def test_no_extracted_evidence_remains_unverified() -> None:
    result = _evaluate(())

    assert result.status is OpportunityValidationStatus.UNVERIFIED
    assert result.reasons == ("no_required_field_evidence_available",)
    assert {field.field_path for field in result.fields} == {
        "opportunity.title",
        "application.deadline",
    }


def test_partial_evidence_does_not_upgrade_missing_noncritical_field() -> None:
    title = _source_field("opportunity.title", value="Research fellowship")

    result = _evaluate(
        (title,),
        authoritative=frozenset({title.source_item_id}),
    )

    assert result.status is OpportunityValidationStatus.PARTIALLY_VERIFIED
    assert "required_field_missing:application.deadline" in result.reasons


def test_all_required_fields_need_explicit_authoritative_evidence_for_verified() -> None:
    title = _source_field("opportunity.title", value="Research fellowship")
    deadline = _source_field("application.deadline", value="2027-03-31")

    result = _evaluate(
        (title, deadline),
        authoritative=frozenset({title.source_item_id, deadline.source_item_id}),
    )

    assert result.status is OpportunityValidationStatus.VERIFIED
    assert result.reasons == ()
    assert result.policy_version == OpportunityValidationPolicy.VERSION
    assert result.rule_set_category == "research_funding"
    assert result.rule_set_version == "test-rules-v1"


def test_missing_critical_field_requires_review() -> None:
    deadline = _source_field("application.deadline", value="2027-03-31")

    result = _evaluate(
        (deadline,),
        authoritative=frozenset({deadline.source_item_id}),
    )

    assert result.status is OpportunityValidationStatus.REVIEW_REQUIRED
    assert "critical_field_missing:opportunity.title" in result.reasons


def test_inferred_critical_field_is_not_verified() -> None:
    title = _source_field(
        "opportunity.title",
        value="Possible research fellowship",
        status=AssertionStatus.INFERRED,
    )
    deadline = _source_field("application.deadline", value="2027-03-31")

    result = _evaluate(
        (title, deadline),
        authoritative=frozenset({title.source_item_id, deadline.source_item_id}),
    )

    assert result.status is OpportunityValidationStatus.REVIEW_REQUIRED
    assert "critical_field_not_explicit:opportunity.title" in result.reasons


def test_explicit_but_non_authoritative_critical_field_requires_review() -> None:
    title = _source_field("opportunity.title", value="Research fellowship")
    deadline = _source_field("application.deadline", value="2027-03-31")

    result = _evaluate((title, deadline))

    assert result.status is OpportunityValidationStatus.REVIEW_REQUIRED
    assert "critical_field_not_authoritative:opportunity.title" in result.reasons


def test_authority_for_one_field_cannot_be_borrowed_by_another_critical_field() -> None:
    title = _source_field("opportunity.title", value="Research fellowship")
    deadline = _source_field("application.deadline", value="2027-03-31")

    result = _evaluate(
        (title, deadline),
        critical=("opportunity.title", "application.deadline"),
        authoritative_by_field={
            "opportunity.title": frozenset({title.source_item_id}),
        },
    )

    assert result.status is OpportunityValidationStatus.REVIEW_REQUIRED
    assert "critical_field_not_authoritative:application.deadline" in result.reasons


def test_conflicting_critical_values_produce_conflicting_assessment() -> None:
    title_a = _source_field("opportunity.title", value="Research fellowship")
    title_b = _source_field("opportunity.title", value="Graduate scholarship")

    result = _evaluate(
        (title_a, title_b),
        authoritative=frozenset({title_a.source_item_id, title_b.source_item_id}),
    )

    assert result.status is OpportunityValidationStatus.CONFLICTING
    assert "critical_field_conflicting:opportunity.title" in result.reasons


def test_noncritical_conflict_requires_review_without_claiming_global_conflict() -> None:
    title = _source_field("opportunity.title", value="Research fellowship")
    deadline_a = _source_field("application.deadline", value="2027-03-31")
    deadline_b = _source_field("application.deadline", value="2027-04-15")

    result = _evaluate(
        (title, deadline_a, deadline_b),
        authoritative=frozenset(
            {title.source_item_id, deadline_a.source_item_id, deadline_b.source_item_id}
        ),
    )

    assert result.status is OpportunityValidationStatus.REVIEW_REQUIRED
    assert "field_conflicting:application.deadline" in result.reasons


def test_conflicting_critical_source_assessment_is_preserved() -> None:
    item_id = new_entity_id()
    evidence_a = Evidence.capture(
        source_item_id=item_id,
        source_item_version=1,
        locator=EvidenceLocator(EvidenceLocatorKind.JSON_POINTER, "/title/a"),
        observed_value="Fellowship",
        at=_NOW,
    )
    evidence_b = Evidence.capture(
        source_item_id=item_id,
        source_item_version=1,
        locator=EvidenceLocator(EvidenceLocatorKind.JSON_POINTER, "/title/b"),
        observed_value="Scholarship",
        at=_NOW,
    )
    assertion_a = ExtractedAssertion.create(
        source_item_id=item_id,
        source_item_version=1,
        field_path="opportunity.title",
        value="Fellowship",
        status=AssertionStatus.EXPLICIT,
        evidence=(evidence_a,),
        confidence=Decimal("0.99"),
        analyzer_version="test-analyzer-v1",
        prompt_version="test-prompt-v1",
        schema_version="test-schema-v1",
        extracted_at=_NOW,
    )
    assertion_b = ExtractedAssertion.create(
        source_item_id=item_id,
        source_item_version=1,
        field_path="opportunity.title",
        value="Scholarship",
        status=AssertionStatus.EXPLICIT,
        evidence=(evidence_b,),
        confidence=Decimal("0.99"),
        analyzer_version="test-analyzer-v1",
        prompt_version="test-prompt-v1",
        schema_version="test-schema-v1",
        extracted_at=_NOW,
    )
    conflict = SourceFieldAssessment(
        source_item_id=item_id,
        source_item_version=1,
        analyzer_version="test-analyzer-v1",
        prompt_version="test-prompt-v1",
        schema_version="test-schema-v1",
        assessed_at=_NOW,
        assessment=FieldAssertionAssessment(
            field_path="opportunity.title",
            status=AssertionStatus.CONFLICTING,
            assertions=(assertion_a, assertion_b),
        ),
    )

    result = _evaluate((conflict,))

    assert result.status is OpportunityValidationStatus.CONFLICTING
    field = next(item for item in result.fields if item.field_path == "opportunity.title")
    assert len(field.assertion_ids) == 2
    assert len(field.evidence_ids) == 2


def test_critical_fields_must_be_required() -> None:
    with pytest.raises(InvalidValueObject, match="subset of required"):
        OpportunityValidationPolicy.evaluate(
            opportunity_id=new_entity_id(),
            opportunity_version=1,
            source_assessments=(),
            rule_set=OpportunityValidationRuleSet(
                category="fellowship",
                version="test-rules-v1",
                required_fields=("opportunity.title",),
                critical_fields=("application.deadline",),
            ),
            authoritative_source_item_ids_by_field={},
            evaluated_at=_NOW,
        )


def test_duplicate_source_field_batch_is_rejected() -> None:
    title = _source_field("opportunity.title", value="Research fellowship")

    with pytest.raises(InvariantViolation, match="same field twice"):
        _evaluate((title, title))


def test_field_rules_require_normalized_dotted_identifiers() -> None:
    with pytest.raises(InvalidValueObject, match="normalized dotted"):
        OpportunityValidationPolicy.evaluate(
            opportunity_id=new_entity_id(),
            opportunity_version=1,
            source_assessments=(),
            rule_set=OpportunityValidationRuleSet(
                category="fellowship",
                version="test-rules-v1",
                required_fields=("Opportunity..Title",),
                critical_fields=(),
            ),
            authoritative_source_item_ids_by_field={},
            evaluated_at=_NOW,
        )


def test_noncritical_required_field_without_authoritative_source_is_partial() -> None:
    title = _source_field("opportunity.title", value="Research fellowship")
    deadline = _source_field("application.deadline", value="2027-03-31")

    result = _evaluate(
        (title, deadline),
        authoritative_by_field={
            "opportunity.title": frozenset({title.source_item_id}),
        },
    )

    assert result.status is OpportunityValidationStatus.PARTIALLY_VERIFIED
    assert "required_field_not_authoritative:application.deadline" in result.reasons


def _approved_profile(rule_set: OpportunityValidationRuleSet):
    draft = OpportunityValidationProfileRevision.create_draft(
        rule_set=rule_set,
        context_key="general",
        at=_NOW - timedelta(days=3),
        actor_reference="test-owner",
        reason="Create an approved profile for policy binding tests.",
    )
    submitted = draft.submit_for_review(
        at=_NOW - timedelta(days=2),
        actor_reference="test-owner",
        reason="Submit the profile for review.",
    )
    return submitted.approve(
        at=_NOW - timedelta(days=1),
        actor_reference="test-owner",
        reason="Approve the profile for policy binding tests.",
    )


def test_assessment_carries_exact_approved_profile_reference() -> None:
    title = _source_field("opportunity.title", value="Research fellowship")
    rule_set = OpportunityValidationRuleSet(
        category="research_funding",
        version="test-rules-v1",
        required_fields=("opportunity.title",),
        critical_fields=("opportunity.title",),
    )
    profile = _approved_profile(rule_set)

    result = OpportunityValidationPolicy.evaluate(
        opportunity_id=new_entity_id(),
        opportunity_version=1,
        source_assessments=(title,),
        rule_set=rule_set,
        validation_profile=profile,
        authoritative_source_item_ids_by_field={
            "opportunity.title": frozenset({title.source_item_id})
        },
        evaluated_at=_NOW,
    )

    assert result.validation_profile_id == profile.profile_id
    assert result.validation_profile_revision == profile.revision
    assert result.validation_profile_context_key == "general"


def test_policy_rejects_draft_profile_even_when_rule_set_matches() -> None:
    rule_set = OpportunityValidationRuleSet(
        category="research_funding",
        version="test-rules-v1",
        required_fields=("opportunity.title",),
        critical_fields=("opportunity.title",),
    )
    draft = OpportunityValidationProfileRevision.create_draft(
        rule_set=rule_set,
        context_key="general",
        at=_NOW - timedelta(days=1),
        actor_reference="test-owner",
        reason="Draft cannot be used for validation.",
    )

    with pytest.raises(InvariantViolation, match="approved validation profile"):
        OpportunityValidationPolicy.evaluate(
            opportunity_id=new_entity_id(),
            opportunity_version=1,
            source_assessments=(),
            rule_set=rule_set,
            validation_profile=draft,
            authoritative_source_item_ids_by_field={},
            evaluated_at=_NOW,
        )


def test_policy_rejects_profile_approved_after_assessment_timestamp() -> None:
    rule_set = OpportunityValidationRuleSet(
        category="research_funding",
        version="test-rules-v1",
        required_fields=("opportunity.title",),
        critical_fields=(),
    )
    approved = _approved_profile(rule_set)

    with pytest.raises(InvariantViolation, match="effective at the assessment timestamp"):
        OpportunityValidationPolicy.evaluate(
            opportunity_id=new_entity_id(),
            opportunity_version=1,
            source_assessments=(),
            rule_set=rule_set,
            validation_profile=replace(
                approved,
                recorded_at=_NOW + timedelta(days=1),
                reviewed_at=_NOW + timedelta(days=1),
            ),
            authoritative_source_item_ids_by_field={},
            evaluated_at=_NOW,
        )


def test_policy_rejects_rule_set_different_from_profile_snapshot() -> None:
    rule_set = OpportunityValidationRuleSet(
        category="research_funding",
        version="test-rules-v1",
        required_fields=("opportunity.title",),
        critical_fields=("opportunity.title",),
    )
    other_rule_set = OpportunityValidationRuleSet(
        category="research_funding",
        version="test-rules-v2",
        required_fields=("opportunity.title",),
        critical_fields=("opportunity.title",),
    )
    approved = _approved_profile(rule_set)

    with pytest.raises(InvariantViolation, match="exactly match the approved profile"):
        OpportunityValidationPolicy.evaluate(
            opportunity_id=new_entity_id(),
            opportunity_version=1,
            source_assessments=(),
            rule_set=other_rule_set,
            validation_profile=approved,
            authoritative_source_item_ids_by_field={},
            evaluated_at=_NOW,
        )


def test_assessment_rejects_partial_profile_binding() -> None:
    title = _source_field("opportunity.title", value="Research fellowship")
    result = _evaluate((title,))

    with pytest.raises(InvariantViolation, match="must include profile ID, revision"):
        replace(result, validation_profile_id=new_entity_id())
