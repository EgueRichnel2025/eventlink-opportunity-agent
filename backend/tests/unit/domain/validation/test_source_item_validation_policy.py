"""Tests for conservative pre-canonical Source Item evidence validation."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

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
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.domain.validation import (
    OpportunityValidationProfileRevision,
    OpportunityValidationRuleSet,
    ScholarshipApplicantScopePolicy,
    SourceItemValidationAssessment,
    SourceItemValidationPolicy,
    SourceItemValidationStatus,
)

_NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
_BATCH = ("extractor-v1", "prompt-v1", "schema-v1")


def _source_item() -> SourceItem:
    source_id = new_entity_id()
    return SourceItem.create(
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="opportunity-001",
            canonical_url="https://organizer.example/opportunities/001",
        ),
        provenance=SourceProvenance(
            source_id=source_id,
            connector_id="official-api",
            original_url="https://organizer.example/opportunities/001",
            retrieved_at=_NOW,
        ),
        content_fingerprint="a" * 64,
        title="Research fellowship",
        normalized_text="Applications close 31 March 2027.",
    )


def _source_field(
    source_item: SourceItem,
    field_path: str,
    *,
    value: str | None = None,
    status: AssertionStatus = AssertionStatus.EXPLICIT,
    batch: tuple[str, str, str] = _BATCH,
) -> SourceFieldAssessment:
    analyzer_version, prompt_version, schema_version = batch
    if status is AssertionStatus.MISSING:
        field = FieldAssertionAssessment(
            field_path=field_path,
            status=status,
            reason="field_not_published",
        )
    else:
        evidence = Evidence.capture(
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            locator=EvidenceLocator(
                kind=EvidenceLocatorKind.JSON_POINTER,
                locator=f"/{field_path.replace('.', '/')}",
            ),
            observed_value=value or "observed value",
            at=_NOW,
        )
        assertion = ExtractedAssertion.create(
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            field_path=field_path,
            value=value or "observed value",
            status=status,
            evidence=(evidence,),
            confidence=Decimal("0.99"),
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
            extracted_at=_NOW,
            inference_rule="test-inference-v1" if status is AssertionStatus.INFERRED else None,
        )
        field = FieldAssertionAssessment(
            field_path=field_path,
            status=status,
            assertions=(assertion,),
        )
    return SourceFieldAssessment(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        analyzer_version=analyzer_version,
        prompt_version=prompt_version,
        schema_version=schema_version,
        assessed_at=_NOW,
        assessment=field,
    )


def _rule_set(
    *,
    required: tuple[str, ...] = ("opportunity.title", "application.deadline"),
    critical: tuple[str, ...] = ("opportunity.title",),
    version: str = "scholarship-v1",
) -> OpportunityValidationRuleSet:
    return OpportunityValidationRuleSet(
        category="scholarship",
        version=version,
        required_fields=required,
        critical_fields=critical,
    )


def _approved_profile(
    rule_set: OpportunityValidationRuleSet | None = None,
    *,
    category: str = "scholarship",
    context_key: str = "general",
) -> OpportunityValidationProfileRevision:
    rules = rule_set or _rule_set()
    draft = OpportunityValidationProfileRevision.create_draft(
        rule_set=rules,
        context_key=context_key,
        at=_NOW - timedelta(days=3),
        actor_reference="test-owner",
        reason="Create the source-item rule profile.",
    )
    submitted = draft.submit_for_review(
        at=_NOW - timedelta(days=2),
        actor_reference="test-owner",
        reason="Submit the profile for review.",
    )
    return submitted.approve(
        at=_NOW - timedelta(days=1),
        actor_reference="test-owner",
        reason="Approve the source-item rule profile.",
    )


def _evaluate(
    source_item: SourceItem,
    source_fields: tuple[SourceFieldAssessment, ...],
    *,
    profile: OpportunityValidationProfileRevision | None = None,
    authoritative: tuple[str, ...] = ("opportunity.title", "application.deadline"),
    source_authorization_version: int | None = 4,
    evaluated_at: datetime = _NOW,
):
    return SourceItemValidationPolicy.evaluate(
        source_item=source_item,
        candidate_category=" SCHOLARSHIP ",
        context_key=" GENERAL ",
        source_assessments=source_fields,
        validation_profile=profile or _approved_profile(),
        source_authorization_version=source_authorization_version,
        authoritative_field_paths=authoritative,
        evaluated_at=evaluated_at,
    )


def test_all_required_fields_explicit_and_authoritative_are_accepted_for_deduplication() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title", value="Research fellowship"),
        _source_field(source_item, "application.deadline", value="2027-03-31"),
    )

    result = _evaluate(source_item, fields)

    assert result.status is SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION
    assert result.reasons == ()
    assert result.source_item_id == source_item.source_item_id
    assert result.source_id == source_item.identity.source_id
    assert result.source_item_version == source_item.version
    assert result.candidate_category == "scholarship"
    assert result.context_key == "general"
    assert result.validation_profile_version == "scholarship-v1"
    assert {field.field_path for field in result.fields} == {
        "opportunity.title",
        "application.deadline",
    }
    assert all(field.source_item_ids == (source_item.source_item_id,) for field in result.fields)


def test_missing_approved_profile_is_a_durable_non_accepted_outcome() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title"),
        _source_field(source_item, "application.deadline"),
    )

    result = SourceItemValidationPolicy.evaluate(
        source_item=source_item,
        candidate_category="scholarship",
        context_key="general",
        source_assessments=fields,
        validation_profile=None,
        source_authorization_version=None,
        authoritative_field_paths=(),
        evaluated_at=_NOW,
    )

    assert result.status is SourceItemValidationStatus.NO_APPROVED_PROFILE
    assert result.reasons == ("no_approved_profile",)
    assert result.fields == ()
    assert result.validation_profile_id is None
    assert len(result.evaluation_key) == 64


def test_missing_required_critical_field_requires_manual_review() -> None:
    source_item = _source_item()
    fields = (_source_field(source_item, "application.deadline"),)

    result = _evaluate(source_item, fields)

    assert result.status is SourceItemValidationStatus.NEEDS_REVIEW
    assert "critical_field_missing:opportunity.title" in result.reasons


def test_inferred_critical_field_is_not_accepted() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title", status=AssertionStatus.INFERRED),
        _source_field(source_item, "application.deadline"),
    )

    result = _evaluate(source_item, fields)

    assert result.status is SourceItemValidationStatus.NEEDS_REVIEW
    assert "critical_field_not_explicit:opportunity.title" in result.reasons


def test_explicit_critical_field_without_authority_requires_review() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title"),
        _source_field(source_item, "application.deadline"),
    )

    result = _evaluate(source_item, fields, authoritative=("application.deadline",))

    assert result.status is SourceItemValidationStatus.NEEDS_REVIEW
    assert "critical_field_not_authoritative:opportunity.title" in result.reasons


def test_missing_noncritical_required_field_is_insufficient_not_accepted() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title"),
        _source_field(source_item, "application.deadline", status=AssertionStatus.MISSING),
    )

    result = _evaluate(source_item, fields)

    assert result.status is SourceItemValidationStatus.INSUFFICIENT_EVIDENCE
    assert "required_field_missing:application.deadline" in result.reasons


def test_inferred_noncritical_required_field_is_insufficient_not_accepted() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title"),
        _source_field(source_item, "application.deadline", status=AssertionStatus.INFERRED),
    )

    result = _evaluate(source_item, fields)

    assert result.status is SourceItemValidationStatus.INSUFFICIENT_EVIDENCE
    assert "required_field_inferred:application.deadline" in result.reasons


def test_conflicting_noncritical_field_requires_review() -> None:
    source_item = _source_item()
    first = _source_field(source_item, "opportunity.title", value="Research fellowship")
    other = _source_field(source_item, "opportunity.title", value="Graduate fellowship")
    conflicting = SourceFieldAssessment(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        analyzer_version=_BATCH[0],
        prompt_version=_BATCH[1],
        schema_version=_BATCH[2],
        assessed_at=_NOW,
        assessment=FieldAssertionAssessment(
            field_path="opportunity.title",
            status=AssertionStatus.CONFLICTING,
            assertions=(
                first.assessment.assertions[0],
                other.assessment.assertions[0],
            ),
        ),
    )
    deadline = _source_field(source_item, "application.deadline")

    result = _evaluate(source_item, (conflicting, deadline))

    assert result.status is SourceItemValidationStatus.NEEDS_REVIEW
    assert "field_conflicting:opportunity.title" in result.reasons


def test_no_extraction_batch_is_not_misreported_as_missing_evidence() -> None:
    source_item = _source_item()

    with pytest.raises(InvariantViolation, match="persisted extraction batch"):
        _evaluate(source_item, ())


def test_profile_must_be_approved_and_effective_for_this_category_and_context() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title"),
        _source_field(source_item, "application.deadline"),
    )
    draft = OpportunityValidationProfileRevision.create_draft(
        rule_set=_rule_set(),
        context_key="general",
        at=_NOW - timedelta(days=1),
        actor_reference="test-owner",
        reason="Draft is not eligible for evaluation.",
    )
    with pytest.raises(InvariantViolation, match="approved profile"):
        _evaluate(source_item, fields, profile=draft)

    approved = _approved_profile()
    with pytest.raises(InvariantViolation, match="category and validation context"):
        _evaluate(source_item, fields, profile=replace(approved, context_key="institutional"))


def test_source_item_version_and_extraction_batch_must_match_exactly() -> None:
    source_item = _source_item()
    other_item = _source_item()
    fields = (_source_field(other_item, "opportunity.title"),)

    with pytest.raises(InvariantViolation, match="exact source-item version"):
        _evaluate(source_item, fields)


def test_one_decision_cannot_mix_extraction_builds() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title"),
        _source_field(
            source_item,
            "application.deadline",
            batch=("extractor-v2", "prompt-v2", "schema-v2"),
        ),
    )

    with pytest.raises(InvariantViolation, match="exactly one analyzer/prompt/schema batch"):
        _evaluate(source_item, fields)


def test_idempotency_key_changes_when_source_authority_revision_changes() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title"),
        _source_field(source_item, "application.deadline"),
    )

    profile = _approved_profile()
    first = _evaluate(
        source_item,
        fields,
        profile=profile,
        source_authorization_version=4,
    )
    repeated = _evaluate(
        source_item,
        fields,
        profile=profile,
        source_authorization_version=4,
    )
    revised_governance = _evaluate(
        source_item,
        fields,
        profile=profile,
        source_authorization_version=5,
    )

    assert first.evaluation_key == repeated.evaluation_key
    assert first.evaluation_key != revised_governance.evaluation_key


def test_idempotency_key_changes_when_effective_authority_expires() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title"),
        _source_field(source_item, "application.deadline"),
    )
    profile = _approved_profile()
    before_expiry = _evaluate(
        source_item,
        fields,
        profile=profile,
        authoritative=("opportunity.title", "application.deadline"),
        source_authorization_version=7,
    )
    after_expiry = _evaluate(
        source_item,
        fields,
        profile=profile,
        authoritative=(),
        source_authorization_version=7,
    )

    assert before_expiry.evaluation_key != after_expiry.evaluation_key


def test_idempotency_key_changes_with_profile_revision() -> None:
    source_item = _source_item()
    fields = (
        _source_field(source_item, "opportunity.title"),
        _source_field(source_item, "application.deadline"),
    )
    first_profile = _approved_profile()
    second_profile = _approved_profile(_rule_set(version="scholarship-v2"))

    first = _evaluate(source_item, fields, profile=first_profile)
    second = _evaluate(source_item, fields, profile=second_profile)

    assert first.evaluation_key != second.evaluation_key


def test_assessment_rejects_accepted_status_when_required_evidence_is_not_authoritative() -> None:
    source_item = _source_item()
    result = _evaluate(
        source_item,
        (
            _source_field(source_item, "opportunity.title"),
            _source_field(source_item, "application.deadline"),
        ),
    )
    weak_field = replace(result.fields[0], has_authoritative_explicit_evidence=False)

    with pytest.raises(InvariantViolation, match="explicit, authoritative evidence"):
        replace(
            result,
            fields=(weak_field, result.fields[1]),
        )


_SCHOLARSHIP_SCOPE_CORPUS_PATH = (
    Path(__file__).parents[3] / "fixtures" / "validation" / "scholarship_applicant_scope_cases.json"
)
_SCHOLARSHIP_SCOPE_CORPUS = json.loads(_SCHOLARSHIP_SCOPE_CORPUS_PATH.read_text())


def _evaluate_scholarship_scope_case(case: dict[str, object]) -> SourceItemValidationAssessment:
    source_item = _source_item()
    rule_set = OpportunityValidationRuleSet(
        category="scholarship",
        version="scholarship-general-v1",
        required_fields=(
            "opportunity.title",
            "opportunity.identifier",
            "eligibility.applicant_types",
            "eligibility.description",
        ),
        critical_fields=(
            "opportunity.title",
            "opportunity.identifier",
            "eligibility.applicant_types",
        ),
    )
    applicant_types = case["applicant_types"]
    eligibility_description = case["eligibility_description"]
    if isinstance(applicant_types, list):
        assert all(isinstance(value, str) for value in applicant_types)
        applicant_types = "; ".join(applicant_types)
    assert isinstance(applicant_types, str)
    assert eligibility_description is None or isinstance(eligibility_description, str)
    fields = [
        _source_field(source_item, "opportunity.title", value="Graduate scholarship"),
        _source_field(source_item, "opportunity.identifier", value="GRAD-2027"),
        _source_field(source_item, "eligibility.applicant_types", value=applicant_types),
    ]
    if eligibility_description is not None:
        fields.append(
            _source_field(
                source_item,
                "eligibility.description",
                value=eligibility_description,
            )
        )
    return _evaluate(
        source_item,
        tuple(fields),
        profile=_approved_profile(rule_set),
        authoritative=(
            "opportunity.title",
            "opportunity.identifier",
            "eligibility.applicant_types",
            "eligibility.description",
        ),
    )


@pytest.mark.parametrize(
    "case",
    _SCHOLARSHIP_SCOPE_CORPUS["cases"],
    ids=lambda case: case["case_id"],
)
def test_scholarship_applicant_scope_annotated_corpus(case: dict[str, object]) -> None:
    result = _evaluate_scholarship_scope_case(case)

    assert result.status.value == case["expected_status"], case["annotation"]
    expected_reason = case["expected_reason"]
    if expected_reason is not None:
        assert expected_reason in result.reasons, case["annotation"]


_GRANTS_GOV_SCOPE_CORPUS_PATH = (
    Path(__file__).parents[3]
    / "fixtures"
    / "validation"
    / "scholarship_grantsgov_observed_cases.json"
)
_GRANTS_GOV_SCOPE_CORPUS = json.loads(_GRANTS_GOV_SCOPE_CORPUS_PATH.read_text())


@pytest.mark.parametrize(
    "case",
    _GRANTS_GOV_SCOPE_CORPUS["cases"],
    ids=lambda case: case["case_id"],
)
def test_grantsgov_observed_scholarship_applicant_scope(case: dict[str, object]) -> None:
    result = _evaluate_scholarship_scope_case(case)

    assert result.status.value == case["expected_status"], case["annotation"]
    expected_reason = case["expected_reason"]
    if expected_reason is not None:
        assert expected_reason in result.reasons, case["annotation"]


def test_scholarship_synthetic_corpus_has_versioned_unique_annotated_cases() -> None:
    assert _SCHOLARSHIP_SCOPE_CORPUS["schema_version"] == "scholarship-applicant-scope-corpus-v1"
    assert _SCHOLARSHIP_SCOPE_CORPUS["corpus_kind"] == "synthetic_annotated_test_cases"
    cases = _SCHOLARSHIP_SCOPE_CORPUS["cases"]
    case_ids = [case["case_id"] for case in cases]

    assert len(case_ids) == len(set(case_ids))
    assert len(cases) >= 30
    assert all(case["language"] in {"en", "fr"} for case in cases)
    assert all(case["annotation"].strip() for case in cases)


def test_grantsgov_observed_corpus_preserves_source_references() -> None:
    assert _GRANTS_GOV_SCOPE_CORPUS["schema_version"] == "grantsgov-scholarship-observations-v1"
    assert _GRANTS_GOV_SCOPE_CORPUS["corpus_kind"] == "source_derived_observations"
    assert _GRANTS_GOV_SCOPE_CORPUS["source_provider"] == "Grants.gov"
    cases = _GRANTS_GOV_SCOPE_CORPUS["cases"]
    case_ids = [case["case_id"] for case in cases]

    assert len(case_ids) == len(set(case_ids))
    assert len(cases) == 3
    for case in cases:
        assert case["opportunity_number"]
        assert case["title"]
        assert case["official_detail_url"].startswith(
            "https://www.grants.gov/search-results-detail/"
        )
        assert case["annotation"].strip()


def test_scholarship_scope_policy_version_is_bound_to_evaluation_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = _SCHOLARSHIP_SCOPE_CORPUS["cases"][1]
    first = _evaluate_scholarship_scope_case(case)

    assert ScholarshipApplicantScopePolicy.VERSION == "scholarship-applicant-scope-v6"
    assert first.policy_version == "source-item-evidence-validation-v7-scholarship-scope"

    monkeypatch.setattr(
        ScholarshipApplicantScopePolicy,
        "VERSION",
        "scholarship-applicant-scope-test-revision",
    )
    revised = _evaluate_scholarship_scope_case(case)

    assert revised.policy_version == first.policy_version
    assert revised.evaluation_key != first.evaluation_key


_BENIN_AFRICA_SCOPE_CORPUS_PATH = (
    Path(__file__).parents[3]
    / "fixtures"
    / "validation"
    / "scholarship_benin_africa_observed_cases.json"
)
_BENIN_AFRICA_SCOPE_CORPUS = json.loads(_BENIN_AFRICA_SCOPE_CORPUS_PATH.read_text())


@pytest.mark.parametrize(
    "case",
    _BENIN_AFRICA_SCOPE_CORPUS["cases"],
    ids=lambda case: case["case_id"],
)
def test_benin_africa_observed_scholarship_applicant_scope(case: dict[str, object]) -> None:
    result = _evaluate_scholarship_scope_case(case)

    assert result.status.value == case["expected_status"], case["annotation"]
    expected_reason = case["expected_reason"]
    if expected_reason is not None:
        assert expected_reason in result.reasons, case["annotation"]


def test_benin_africa_observed_corpus_preserves_official_provenance_and_deadline_state() -> None:
    assert (
        _BENIN_AFRICA_SCOPE_CORPUS["schema_version"] == "benin-africa-scholarship-observations-v1"
    )
    assert (
        _BENIN_AFRICA_SCOPE_CORPUS["corpus_kind"]
        == "source_derived_official_notices_and_programme_guidance"
    )
    cases = _BENIN_AFRICA_SCOPE_CORPUS["cases"]
    case_ids = [case["case_id"] for case in cases]

    assert len(cases) == 68
    assert len(case_ids) == len(set(case_ids))
    assert all(case["official_source_url"].startswith("https://") for case in cases)
    assert all(case["source_title"].strip() for case in cases)
    assert all(case["applicant_types"].strip() for case in cases)
    assert all(case["eligibility_description"].strip() for case in cases)
    assert all(case["application_channel"].strip() for case in cases)
    assert {case["availability_at_observation"] for case in cases} >= {
        "open",
        "closed_historical",
        "deadline_on_observation_date",
        "partner_specific_deadlines",
    }
    assert any(case["application_deadline"] == "2027-01-08" for case in cases)
    assert any(case["application_deadline"] == "2027-01-12T12:30:00+01:00" for case in cases)
    assert any(case["application_deadline"] == "2027-02-05T23:59:00+01:00" for case in cases)
    assert any(case["application_deadline"] == "2026-12-28" for case in cases)
    assert any(case["application_deadline"] == "2026-12-11" for case in cases)
    assert any(case["application_deadline"] == "2026-08-30" for case in cases)
    assert sum(case["application_deadline"] == "2027-01-15" for case in cases) == 7
    assert any(case["application_deadline"] == "2026-05-15" for case in cases)
    assert any(case["application_deadline"] == "2026-12-15T17:00:00" for case in cases)
    assert sum(case["application_deadline"] == "2026-11-01T23:59:00" for case in cases) == 2
    assert any(case["application_deadline"] == "2026-11-30" for case in cases)
    assert any(case["application_deadline"] == "2026-06-30" for case in cases)
    assert any(case["application_deadline"] == "2026-11-15" for case in cases)
    assert any(case["application_deadline"] == "2027-01-29" for case in cases)
    assert sum(case["application_deadline"] == "2027-01-15" for case in cases) == 7
    assert any(case["application_deadline"] == "2027-02-28" for case in cases)
    assert any(case["application_deadline"] == "2027-01-15T14:00:00+01:00" for case in cases)
    assert any(case["application_deadline"] == "2027-01-21T06:00:00+03:00" for case in cases)
    assert any(case["application_deadline"] == "2027-02-01T14:00:00+01:00" for case in cases)
    assert any(case["application_deadline"] == "2027-03-29T23:59:00+08:00" for case in cases)
    assert any(case["application_deadline"] == "2026-11-18T17:00:00+03:00" for case in cases)
    assert sum(case["application_deadline"] == "2026-12-24T17:00:00+03:00" for case in cases) == 2
    assert any(case["application_deadline"] == "2027-02-26T17:00:00+03:00" for case in cases)
    assert any(case["application_deadline"] == "2027-02-23T17:00:00+03:00" for case in cases)
    assert any(case["application_deadline"] == "2026-12-25" for case in cases)
    assert any(
        case["application_deadline"] == "2027-01-08" and "Rwanda" in case["country_context"]
        for case in cases
    )
    assert (
        sum(
            case["application_deadline"] == "2027-01-15" and "Rwanda" in case["country_context"]
            for case in cases
        )
        == 1
    )
    assert any(case["application_deadline"] == "2027-02-22" for case in cases)
    assert any(case["application_deadline"] == "2027-01-10" for case in cases)
    assert sum(case["application_deadline"] == "2027-01-31" for case in cases) == 2
    assert any(
        case["application_deadline"] == "2026-11-15" and "Tsukuba" in case["programme_title"]
        for case in cases
    )
    assert any(
        case["availability_at_observation"] == "application_closed_selection_pending"
        for case in cases
    )
    assert {case["case_id"] for case in cases} >= {
        "togo-mext-government-scholarship-2027-historical",
        "nigeria-stipendium-hungaricum-2027-2028-deadline-on-observation-day",
        "nigeria-kwara-state-undergraduate-scholarship-2026-historical",
        "ghana-stipendium-hungaricum-2027-2028",
        "ghana-saudi-university-scholarships-2026-historical",
        "ghana-uds-daad-in-country-in-region-mphil-2027-historical",
        "ghana-getfund-local-scholarships-2026-2027-historical",
        "ghana-presidential-west-african-scholarship-initiative-2026-historical",
        "burkina-sigobs-specific-post-primary-scholarship-2026",
        "burkina-sigobs-specific-secondary-scholarship-2026",
        "burkina-sigobs-excellence-vocational-scholarship-2026",
        "burkina-sigobs-excellence-secondary-scholarship-2026",
        "burkina-sigobs-excellence-post-primary-scholarship-2026",
        "togo-india-ayush-iccr-scholarship-2026-2027-historical",
        "senegal-eismv-12-master-scholarships-animal-health-2026-historical",
        "burkina-2ie-undergraduate-national-scholarship-2026-2027-historical",
        "burkina-esmt-ouagadougou-undergraduate-national-scholarship-2026-2027-historical",
        "cote-divoire-domestic-tertiary-scholarship-programme-guidance",
        "cote-divoire-overseas-tertiary-scholarship-programme-guidance",
        "niger-mfpte-24-professional-scholarship-competitions-2026-2027-selection-pending",
        "liberia-government-local-scholarship-2026-2027-historical-extension",
        "liberia-moa-gvl-agriculture-scholarship-2026-2027-historical",
        "liberia-university-geneva-meig-scholarship-2027-2028-historical",
        "liberia-ministry-140-local-scholarships-classes-2025-2026-programme-guidance",
        "liberia-gbowee-peace-foundation-2026-scholarship-historical",
        "sierra-leone-mthe-national-grant-in-aid-programme-guidance",
        "guinea-mesrs-biometric-enrolment-student-maintenance-scholarship-guidance-2026-2027",
        "liberia-university-tsukuba-pepp-scholarship-2027-2029-historical",
        "gambia-pmo-civil-service-scholarship-application-guidance",
        "gambia-nyss-tvet-full-scholarship-stipend-programme-guidance",
        "mali-morocco-government-scholarships-2026-2027-historical",
        "mali-india-africa-maitri-iccr-scholarships-2026-2027-historical",
        "mali-china-government-master-doctoral-scholarships-2027-2028-historical",
        "mali-mofcom-csc-china-master-doctoral-scholarships-2026-2027-historical",
        "mali-russia-government-scholarships-300-2026-2027-historical",
        "mali-cenou-national-scholarship-policy-and-moncENOU-guidance",
        "mali-cenou-new-baccalaureates-june-2026-scholarship-application-campaign",
        "uganda-china-government-scholarship-2027-2028",
        "uganda-stipendium-hungaricum-scholarship-2027-2028",
        "uganda-mauritius-africa-scholarship-scheme-2027",
        "tanzania-stipendium-hungaricum-scholarship-2027-2028",
        "tanzania-nagoya-university-g30-undergraduate-scholarship-2027",
        "kenya-stipendium-hungaricum-scholarship-2027-2028",
        "kenya-youth-of-excellence-china-scholarship-2027-2028",
        "kenya-chinese-government-scholarships-2027-2028-historical",
        "kenya-elimu-scholarship-2027-general-learners-historical",
        "kenya-elimu-scholarship-2027-refugee-learners-historical",
        "kenya-cuba-government-medicine-scholarships-2027-2028",
        "kenya-mauritius-africa-scholarship-scheme-2027",
        "zambia-mshe-tevet-bursary-2027-academic-year-historical",
        "rwanda-china-government-scholarships-2027-2028",
        "rwanda-stipendium-hungaricum-scholarships-2027-2028",
        "rwanda-mauritius-africa-scholarship-scheme-2027",
        "ejust-ticad9-african-scholarships-sti-fall-2027",
        "south-africa-funza-lushaka-teacher-education-bursary-2027-new-applicants",
        "south-africa-dsac-heritage-studies-bursary-2027",
    }


def test_morocco_2026_2027_communique_preserves_all_three_degree_quotas() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "mali-morocco-government-scholarships-2026-2027-historical"
    )

    assert (
        "155 places de licence, 25 places de master et 10 places de doctorat"
        in case["eligibility_description"]
    )
    assert "190 places" in case["eligibility_description"]
    assert "5 000 FCFA non remboursables" in case["application_channel"]
    assert case["application_deadline"] == "2026-07-24T17:00:00"
    assert "divergence avec le résumé HTML" in case["annotation"]


def test_china_22_awards_are_distinct_from_30_malian_nominees() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"]
        == "mali-china-government-master-doctoral-scholarships-2027-2028-historical"
    )

    assert "22 bourses" in case["eligibility_description"]
    assert "30 meilleurs dossiers" in case["application_channel"]
    assert "sélection définitive" in case["application_channel"]
    assert case["application_deadline"] == "2026-12-11T16:00:00"


def test_mofcom_ten_candidate_files_are_not_ten_confirmed_scholarships() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"]
        == "mali-mofcom-csc-china-master-doctoral-scholarships-2026-2027-historical"
    )

    assert "ne publie pas de quota final de bourses" in case["eligibility_description"]
    assert "dix dossiers" in case["eligibility_description"]
    assert "5 000 FCFA" in case["application_channel"]
    assert "et non à un quota confirmé de dix bourses" in case["annotation"]


def test_india_africa_maitri_case_preserves_award_count_age_and_course_exclusions() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "mali-india-africa-maitri-iccr-scholarships-2026-2027-historical"
    )

    assert "20 scholarships" in case["eligibility_description"]
    assert "18–40 years" in case["eligibility_description"]
    assert "no older than 50" in case["eligibility_description"]
    assert "nursing" in case["eligibility_description"]
    assert case["application_opening_date"] == "2026-02-27"
    assert case["application_deadline"] == "2026-04-15"


def test_russia_300_award_call_distinguishes_covered_and_uncovered_costs() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "mali-russia-government-scholarships-300-2026-2027-historical"
    )

    assert "300 bourses" in case["eligibility_description"]
    assert "couvre les frais de formation" in case["application_channel"]
    assert "visa, logement" in case["application_channel"]
    assert case["application_deadline"] == "2025-12-26T17:30:00"


def test_cenou_2026_new_baccalaureates_campaign_does_not_invent_a_deadline() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"]
        == "mali-cenou-new-baccalaureates-june-2026-scholarship-application-campaign"
    )

    assert case["availability_at_observation"] == "published_deadline_not_stated_on_article"
    assert case["application_deadline"] is None
    assert "aucune date de clôture" in case["annotation"]


def test_uganda_china_scholarship_separates_candidate_deadline_from_government_nomination() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "uganda-china-government-scholarship-2027-2028"
    )

    assert case["application_deadline"] == "2027-01-29"
    assert "Eight new scholarship places" in case["eligibility_description"]
    assert "five postgraduate back-up candidates" in case["eligibility_description"]
    assert "22 January 2027" in case["application_channel"]
    assert "29 January 2027" in case["application_channel"]
    assert "16 November 2026" in case["annotation"]
    assert "not assumed to be the publication date" in case["annotation"]


def test_uganda_stipendium_hungaricum_preserves_two_stage_candidate_application() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "uganda-stipendium-hungaricum-scholarship-2027-2028"
    )

    assert case["application_deadline"] == "2027-01-15"
    assert "CGPA of at least 3.60" in case["eligibility_description"]
    assert "two years of relevant work experience" in case["eligibility_description"]
    assert "apply.stipendiumhungaricum.hu" in case["application_channel"]
    assert "scholarships@education.go.ug" in case["application_channel"]
    assert "22 January 2027" in case["application_channel"]


def test_mauritius_africa_scholarship_preserves_age_limits_and_kampala_submission() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "uganda-mauritius-africa-scholarship-scheme-2027"
    )

    assert case["application_deadline"] == "2027-02-28"
    assert "below 26" in case["eligibility_description"]
    assert "under 40" in case["eligibility_description"]
    assert "Consulate of the Republic of Mauritius in Kampala" in case["application_channel"]
    assert "No scholarship coverage" in case["annotation"]


def test_tanzania_stipendium_hungaricum_preserves_cet_deadline_and_benefit_caveat() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "tanzania-stipendium-hungaricum-scholarship-2027-2028"
    )

    assert case["application_deadline"] == "2027-01-15T14:00:00+01:00"
    assert (
        "exclusively through the official Stipendium Hungaricum online application system"
        in case["application_channel"]
    )
    assert "email and hard-copy applications are not accepted" in case["application_channel"]
    assert "may not meet all living costs" in case["eligibility_description"]


def test_nagoya_g30_second_round_is_programme_limited_and_not_an_admission_guarantee() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "tanzania-nagoya-university-g30-undergraduate-scholarship-2027"
    )

    assert case["application_deadline"] == "2027-01-21T06:00:00+03:00"
    assert "only for selected programmes" in case["application_channel"]
    assert "Admission does not guarantee a scholarship award" in case["eligibility_description"]
    assert "JPY 500,000" in case["eligibility_description"]


def test_kenya_stipendium_hungaricum_keeps_tempus_and_ministry_deadlines_separate() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "kenya-stipendium-hungaricum-scholarship-2027-2028"
    )

    assert case["application_deadline"] == "2027-02-01T14:00:00+01:00"
    assert "Second Class Upper Division" in case["eligibility_description"]
    assert "under 38" in case["eligibility_description"]
    assert "under 45" in case["eligibility_description"]
    assert "do not fully cover living costs" in case["eligibility_description"]
    assert "17:00 Kenya time" in case["application_channel"]
    assert "mandatory preliminary selection" in case["application_channel"]


def test_kenya_youth_of_excellence_china_preserves_professional_scope_and_csc_gate() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "kenya-youth-of-excellence-china-scholarship-2027-2028"
    )

    assert case["application_deadline"] == "2027-03-29T23:59:00+08:00"
    assert "200 full scholarships" in case["eligibility_description"]
    assert "at least three years of work experience" in case["eligibility_description"]
    assert "under 45" in case["eligibility_description"]
    assert "one of the 92 participating subprogrammes" in case["application_channel"]
    assert "agency code 1563" in case["application_channel"]
    assert "accepts individual applications" in case["application_channel"]


def test_kenya_chinese_government_scholarship_preserves_fifteen_awards_and_national_gate() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "kenya-chinese-government-scholarships-2027-2028-historical"
    )

    assert case["application_deadline"] == "2026-11-18T17:00:00+03:00"
    assert "15 Chinese Government Scholarships" in case["eligibility_description"]
    assert "Second Class Upper Division" in case["eligibility_description"]
    assert "agency number 4041" in case["application_channel"]
    assert "preliminary selection is mandatory" in case["application_channel"]
    assert case["availability_at_observation"] == "closed_historical"


def test_kenya_elimu_general_learners_case_keeps_kjsea_threshold_and_benefits() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "kenya-elimu-scholarship-2027-general-learners-historical"
    )

    assert case["application_deadline"] == "2026-12-24T17:00:00+03:00"
    assert "45 KJSEA points" in case["eligibility_description"]
    assert "regardless of their achievement level" in case["eligibility_description"]
    assert "all 47 counties" in case["eligibility_description"]
    assert "three-year award covers school fees" in case["eligibility_description"]
    assert "Forms are supplied free of charge" in case["application_channel"]
    assert case["availability_at_observation"] == "closed_historical"


def test_kenya_elimu_refugee_case_keeps_camp_scope_and_gender_thresholds() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "kenya-elimu-scholarship-2027-refugee-learners-historical"
    )

    assert case["application_deadline"] == "2026-12-24T17:00:00+03:00"
    assert "Kakuma, Kalobeyei and Dadaab" in case["eligibility_description"]
    assert "Refugee boys generally need at least 45 points" in case["eligibility_description"]
    assert "refugee girls may be considered from 36 points" in case["eligibility_description"]
    assert "Camp Manager" in case["application_channel"]
    assert "Sub-County Director of Education" in case["application_channel"]


def test_kenya_cuba_medicine_call_preserves_four_awards_and_self_funded_airfare() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "kenya-cuba-government-medicine-scholarships-2027-2028"
    )

    assert case["application_deadline"] == "2027-02-26T17:00:00+03:00"
    assert "four scholarships" in case["eligibility_description"]
    assert "KCSE mean grade of B (plain)" in case["eligibility_description"]
    assert "at least six years of validity" in case["eligibility_description"]
    assert "paying their own air ticket" in case["eligibility_description"]
    assert "translated into Spanish" in case["application_channel"]


def test_kenya_mauritius_africa_call_preserves_national_nomination_and_fifteen_awards() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "kenya-mauritius-africa-scholarship-scheme-2027"
    )

    assert case["application_deadline"] == "2027-02-23T17:00:00+03:00"
    assert "15 scholarships" in case["eligibility_description"]
    assert "two continuous years" in case["eligibility_description"]
    assert "Upper Second Class Honours" in case["eligibility_description"]
    assert "must not be sent directly to the Mauritian Ministry" in case["application_channel"]
    assert "confirmed HEI seat" in case["application_channel"]


def test_zambia_tevet_bursary_keeps_vulnerability_criteria_and_historical_closure() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "zambia-mshe-tevet-bursary-2027-academic-year-historical"
    )

    assert case["application_deadline"] == "2026-12-25"
    assert "Social Welfare Department's vulnerability criteria" in case["eligibility_description"]
    assert "no more than 35 years old" in case["eligibility_description"]
    assert "100% tuition and examination fees" in case["eligibility_description"]
    assert "tevetbursary.mots.gov.zm" in case["application_channel"]
    assert case["availability_at_observation"] == "closed_historical"


def test_rwanda_china_scholarships_preserve_science_threshold_and_hec_csc_routes() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "rwanda-china-government-scholarships-2027-2028"
    )

    assert case["application_deadline"] == "2027-01-08"
    assert "science-related academic background" in case["eligibility_description"]
    assert "80% in the 2025 Senior Six" in case["eligibility_description"]
    assert "Second Class Upper Division" in case["eligibility_description"]
    assert "Type A" in case["application_channel"]
    assert "agency number 6461" in case["application_channel"]
    assert "pre-admission document" in case["application_channel"]


def test_rwanda_stipendium_hungaricum_requires_both_online_portals() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "rwanda-stipendium-hungaricum-scholarships-2027-2028"
    )

    assert case["application_deadline"] == "2027-01-15"
    assert (
        "IELTS certificate with a minimum score of 6.5 is an added advantage"
        in case["eligibility_description"]
    )
    assert "HEC MIS application" in case["application_channel"]
    assert "apply.stipendiumhungaricum.hu" in case["application_channel"]
    assert "both HEC MIS" in case["annotation"]


def test_rwanda_mass_preserves_age_limits_public_university_and_partial_living_support() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "rwanda-mauritius-africa-scholarship-scheme-2027"
    )

    assert case["application_deadline"] == "2027-02-22"
    assert "above 18 and below 26" in case["eligibility_description"]
    assert "below 40" in case["eligibility_description"]
    assert "full-time, on-campus" in case["eligibility_description"]
    assert "contributes towards living expenses" in case["eligibility_description"]
    assert "return air travel" in case["eligibility_description"]
    assert "HEC MIS" in case["application_channel"]


def test_ejust_ticad9_distinguishes_degree_scholarships_from_postdoctoral_fellowships() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "ejust-ticad9-african-scholarships-sti-fall-2027"
    )

    assert case["application_deadline"] == "2027-01-10"
    assert "20 MSc scholarships" in case["eligibility_description"]
    assert "22 PhD scholarships" in case["eligibility_description"]
    assert "10 postdoctoral fellowship places" in case["eligibility_description"]
    assert "flight tickets" in case["eligibility_description"]
    assert "up to six months" in case["eligibility_description"]
    assert "research proposal" in case["application_channel"]


def test_funza_lushaka_new_applicants_keep_age_citizenship_and_returning_deadline_separate() -> (
    None
):
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"]
        == "south-africa-funza-lushaka-teacher-education-bursary-2027-new-applicants"
    )

    assert case["application_deadline"] == "2027-01-31"
    assert "South African citizens" in case["eligibility_description"]
    assert "below the age of 30" in case["eligibility_description"]
    assert "two or more national priority subject areas" in case["eligibility_description"]
    assert "same number of years" in case["eligibility_description"]
    assert "new applicants on 31 January 2027" in case["application_channel"]
    assert "30 November 2026" in case["application_channel"]


def test_dsac_heritage_bursary_preserves_individual_scope_academic_and_income_thresholds() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "south-africa-dsac-heritage-studies-bursary-2027"
    )

    assert case["application_deadline"] == "2027-01-31"
    assert "South African citizens" in case["eligibility_description"]
    assert "no older than 40" in case["eligibility_description"]
    assert "65% academic performance" in case["eligibility_description"]
    assert "R350,000" in case["eligibility_description"]
    assert "up to R110,000 per student" in case["eligibility_description"]
    assert "45–50 applicants" in case["eligibility_description"]
    assert "online application platform" in case["application_channel"]


def test_student_applicant_type_with_university_affiliation_is_not_institutional() -> None:
    result = _evaluate_scholarship_scope_case(
        {
            "applicant_types": "Étudiants allocataires des Universités Publiques du Bénin",
            "eligibility_description": (
                "Chaque étudiant doit soumettre sa demande en ligne après son inscription "
                "dans une université publique du Bénin."
            ),
        }
    )

    assert result.status is SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION
    assert result.reasons == ()


def test_benin_africa_observed_corpus_deadline_states_match_observation_date() -> None:
    observed_at = date.fromisoformat(_BENIN_AFRICA_SCOPE_CORPUS["observed_at"])
    for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]:
        deadline_value = case["application_deadline"]
        availability = case["availability_at_observation"]
        opening_value = case.get("application_opening_date")
        if opening_value is not None:
            opening_date = date.fromisoformat(opening_value)
            assert opening_date > observed_at if availability == "scheduled_opening" else True
        if availability == "application_closed_selection_pending":
            selection_date = date.fromisoformat(case["selection_event_date"])
            assert selection_date > observed_at, case["case_id"]
        if deadline_value is None:
            assert availability in {
                "published_deadline_not_stated_on_article",
                "partner_specific_deadlines",
                "programme_specific_deadlines",
                "programme_guidance_no_current_call",
                "application_closed_selection_pending",
            }
            continue
        if "T" in deadline_value:
            deadline = datetime.fromisoformat(deadline_value).date()
        else:
            deadline = date.fromisoformat(deadline_value)
        if availability in {"open", "scheduled_opening"}:
            assert deadline > observed_at, case["case_id"]
        elif availability == "closed_historical":
            assert deadline <= observed_at, case["case_id"]
        elif availability == "deadline_on_observation_date":
            assert deadline == observed_at, case["case_id"]
        elif availability == "application_closed_selection_pending":
            assert deadline <= observed_at, case["case_id"]
        else:
            pytest.fail(f"Unexpected deadline state for {case['case_id']}: {availability}")


def test_ghana_saudi_scholarship_uses_explicit_deadline_over_stale_open_badge() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "ghana-saudi-university-scholarships-2026-historical"
    )

    assert case["availability_at_observation"] == "closed_historical"
    assert case["application_deadline"] == "2026-10-28"
    assert "Open" in case["application_channel"]
    assert "stale" in case["annotation"]


def test_stipendium_hungaricum_keeps_national_and_global_deadlines_distinct() -> None:
    nigeria = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "nigeria-stipendium-hungaricum-2027-2028-deadline-on-observation-day"
    )
    ghana = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "ghana-stipendium-hungaricum-2027-2028"
    )

    assert nigeria["application_deadline"] == "2026-12-28"
    assert nigeria["availability_at_observation"] == "deadline_on_observation_date"
    assert "28 December 2026" in nigeria["application_channel"]
    assert "1 February 2027" in nigeria["application_channel"]
    assert ghana["application_deadline"] == "2027-01-16"
    assert ghana["availability_at_observation"] == "open"
    assert "1 February 2027" in ghana["application_channel"]
    assert nigeria["supporting_source_urls"] == ghana["supporting_source_urls"]


def test_togo_mext_observation_preserves_country_specific_categories_and_deadline() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "togo-mext-government-scholarship-2027-historical"
    )

    assert case["application_deadline"] == "2026-06-03T16:00:00"
    assert case["availability_at_observation"] == "closed_historical"
    assert "Research Students" in case["applicant_types"]
    assert "Undergraduate Students" in case["applicant_types"]
    assert "Togo" in case["official_source_url"] or "Togo" in case["country_context"]
    assert "culture@aj.mofa.go.jp" in case["application_channel"]


def test_uds_daad_observation_keeps_sub_saharan_individual_scope_and_two_applications() -> None:
    case = next(
        case
        for case in _BENIN_AFRICA_SCOPE_CORPUS["cases"]
        if case["case_id"] == "ghana-uds-daad-in-country-in-region-mphil-2027-historical"
    )

    assert case["application_deadline"] == "2026-11-12"
    assert case["availability_at_observation"] == "closed_historical"
    assert "nationals or permanent residents" in case["applicant_types"]
    assert "DAAD Portal" in case["application_channel"]
    assert "separately applies for admission" in case["application_channel"]
