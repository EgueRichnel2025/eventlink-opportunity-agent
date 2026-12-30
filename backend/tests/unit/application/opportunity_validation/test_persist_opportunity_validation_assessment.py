"""Application safeguards for persisting version-bound validation assessments."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from opportunity_agent.application.contracts.commands import (
    PersistOpportunityValidationAssessmentCommand,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.application.use_cases.opportunity_validation import (
    PersistOpportunityValidationAssessment,
)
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
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.authoritative_field_grant import (
    AuthoritativeFieldGrant,
    FieldAuthorityBasis,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    SourceAccessMethod,
    SourceOperation,
)
from opportunity_agent.domain.validation import (
    OpportunityValidationPolicy,
    OpportunityValidationProfileRevision,
    OpportunityValidationProfileStatus,
    OpportunityValidationRuleSet,
)

_NOW = datetime(2026, 12, 27, 16, 0, tzinfo=UTC)
_AUTHORITY_REFERENCE = "https://issuer.example.org/about"


def make_evaluation():
    source_item_id = new_entity_id()
    provider_source_id = new_entity_id()
    evidence = Evidence.capture(
        source_item_id=source_item_id,
        source_item_version=2,
        locator=EvidenceLocator(
            kind=EvidenceLocatorKind.JSON_POINTER,
            locator="/opportunity/title",
        ),
        observed_value="International research fellowship",
        at=_NOW,
    )
    assertion = ExtractedAssertion.create(
        source_item_id=source_item_id,
        source_item_version=2,
        field_path="opportunity.title",
        value="International research fellowship",
        status=AssertionStatus.EXPLICIT,
        evidence=(evidence,),
        confidence=Decimal("0.99"),
        analyzer_version="test-analyzer-v2",
        prompt_version="test-prompt-v2",
        schema_version="test-schema-v2",
        extracted_at=_NOW,
    )
    source_assessment = SourceFieldAssessment(
        source_item_id=source_item_id,
        source_item_version=2,
        analyzer_version="test-analyzer-v2",
        prompt_version="test-prompt-v2",
        schema_version="test-schema-v2",
        assessed_at=_NOW,
        assessment=FieldAssertionAssessment(
            field_path="opportunity.title",
            status=AssertionStatus.EXPLICIT,
            assertions=(assertion,),
        ),
    )
    opportunity = CanonicalOpportunity.create(
        title="International research fellowship",
        category="fellowship",
        source_item_ids=frozenset({source_item_id}),
        at=_NOW,
        organizer="Research Institute",
    )
    rule_set = OpportunityValidationRuleSet(
        category="fellowship",
        version="fellowship-v1",
        required_fields=("opportunity.title", "application.deadline"),
        critical_fields=("opportunity.title",),
    )
    draft = OpportunityValidationProfileRevision.create_draft(
        rule_set=rule_set,
        context_key="general",
        at=_NOW - timedelta(days=3),
        actor_reference="test-owner",
        reason="Create the profile used by this assessment test.",
    )
    submitted = draft.submit_for_review(
        at=_NOW - timedelta(days=2),
        actor_reference="test-owner",
        reason="Submit the profile for owner review.",
    )
    approved_profile = submitted.approve(
        at=_NOW - timedelta(days=1),
        actor_reference="test-owner",
        reason="Approve the profile for this test.",
    )
    assessment = OpportunityValidationPolicy.evaluate(
        opportunity_id=opportunity.opportunity_id,
        opportunity_version=opportunity.version.value,
        source_assessments=(source_assessment,),
        rule_set=rule_set,
        validation_profile=approved_profile,
        authoritative_source_item_ids_by_field={
            "opportunity.title": frozenset({source_item_id}),
        },
        evaluated_at=_NOW,
    )
    return opportunity, assessment, assertion, source_item_id, provider_source_id


def make_profile_for_assessment(assessment):
    assert assessment.validation_profile_id is not None
    assert assessment.validation_profile_revision is not None
    assert assessment.validation_profile_context_key is not None
    rule_set = OpportunityValidationRuleSet(
        category=assessment.rule_set_category,
        version=assessment.rule_set_version,
        required_fields=tuple(field.field_path for field in assessment.fields if field.required),
        critical_fields=tuple(field.field_path for field in assessment.fields if field.critical),
    )
    approved_at = assessment.evaluated_at - timedelta(days=1)
    return OpportunityValidationProfileRevision(
        profile_id=assessment.validation_profile_id,
        revision=assessment.validation_profile_revision,
        rule_set=rule_set,
        context_key=assessment.validation_profile_context_key,
        status=OpportunityValidationProfileStatus.APPROVED,
        recorded_at=approved_at,
        decided_by="test-owner",
        change_reason="Approved profile reconstructed for persistence tests.",
        reviewed_at=approved_at,
    )


def make_authorization_revision(
    source_id: EntityId,
    *,
    grants: frozenset[AuthoritativeFieldGrant] = frozenset(),
    status: GovernanceStatus = GovernanceStatus.APPROVED,
    review_due_at: datetime = _NOW + timedelta(days=90),
) -> SourceAuthorizationRevision:
    authorization = SourceAuthorization(
        source_id=source_id,
        source_name="Official research program",
        governance_status=status,
        approved_scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.OFFICIAL_API,
                        operation=SourceOperation.ANALYZE_CONTENT,
                        content_type="application/json",
                        purpose="opportunity_discovery",
                    )
                }
            )
        )
        if status is GovernanceStatus.APPROVED
        else None,
        policy_reference="https://issuer.example.org/terms",
        policy_version="2026-12",
        reviewed_at=_NOW - timedelta(days=2),
        review_due_at=review_due_at,
        authoritative_fields=grants,
    )
    return SourceAuthorizationRevision(
        authorization=authorization,
        version=3,
        recorded_at=_NOW - timedelta(days=2),
        decided_by="test-reviewer",
        change_reason="Reviewed source authority for the test.",
    )


def title_authority_grant(
    *,
    category: str = "fellowship",
    field_path: str = "opportunity.title",
) -> AuthoritativeFieldGrant:
    return AuthoritativeFieldGrant(
        category=category,
        field_path=field_path,
        basis=FieldAuthorityBasis.OFFICIAL_ORGANIZER_OR_PROGRAM,
        basis_reference=_AUTHORITY_REFERENCE,
    )


class Context:
    def __init__(self, transaction):
        self.transaction = transaction

    async def __aenter__(self):
        return self.transaction

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None


def make_use_case(
    opportunity,
    assessment,
    assessment_assertions,
    provider_source_id: EntityId,
    *,
    linked_version: int = 2,
    grants: frozenset[AuthoritativeFieldGrant] | None = None,
    governance_status: GovernanceStatus = GovernanceStatus.APPROVED,
    review_due_at: datetime = _NOW + timedelta(days=90),
):
    opportunities = SimpleNamespace(
        get_version=AsyncMock(return_value=opportunity),
        get_linked_source_item_version=AsyncMock(return_value=linked_version),
    )
    source_item_model = SimpleNamespace(identity=SimpleNamespace(source_id=provider_source_id))
    source_items = SimpleNamespace(get_version=AsyncMock(return_value=source_item_model))
    authority_revision = make_authorization_revision(
        provider_source_id,
        grants=(grants if grants is not None else frozenset({title_authority_grant()})),
        status=governance_status,
        review_due_at=review_due_at,
    )
    source_authorizations = SimpleNamespace(get_current=AsyncMock(return_value=authority_revision))
    validation_repository = SimpleNamespace(add=AsyncMock())
    profile_repository = SimpleNamespace(
        get_approved_version=AsyncMock(return_value=make_profile_for_assessment(assessment))
    )
    catalog_transaction = SimpleNamespace(
        opportunities=opportunities,
        source_items=source_items,
        source_authorizations=source_authorizations,
        opportunity_validation_profiles=profile_repository,
        opportunity_validation_assessments=validation_repository,
        commit=AsyncMock(),
    )
    assertion_repository = SimpleNamespace(
        list_assertions_by_ids=AsyncMock(return_value=assessment_assertions)
    )
    assertion_transaction = SimpleNamespace(source_assertions=assertion_repository)
    use_case = PersistOpportunityValidationAssessment(
        catalog_unit_of_work=Context(catalog_transaction),
        source_assertion_unit_of_work=Context(assertion_transaction),
    )
    return use_case, catalog_transaction, assertion_repository


@pytest.mark.asyncio
async def test_persists_assessment_after_registry_and_exact_provenance_checks() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    use_case, catalog, assertion_repository = make_use_case(
        opportunity,
        assessment,
        (assertion,),
        provider_source_id,
    )

    result = await use_case.execute(
        PersistOpportunityValidationAssessmentCommand(assessment=assessment)
    )

    assert result.persisted is True
    assert result.assessment == assessment
    catalog.opportunity_validation_assessments.add.assert_awaited_once_with(assessment)
    catalog.opportunity_validation_profiles.get_approved_version.assert_awaited_once_with(
        assessment.validation_profile_id,
        assessment.validation_profile_revision,
        at=assessment.evaluated_at,
        for_update=True,
    )
    catalog.commit.assert_awaited_once()
    catalog.source_authorizations.get_current.assert_awaited_once_with(
        provider_source_id, for_update=True
    )
    title = next(item for item in assessment.fields if item.field_path == "opportunity.title")
    assertion_repository.list_assertions_by_ids.assert_awaited_once_with(title.assertion_ids)


@pytest.mark.asyncio
async def test_unbound_assessment_cannot_be_persisted() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    unbound = replace(
        assessment,
        validation_profile_id=None,
        validation_profile_revision=None,
        validation_profile_context_key=None,
    )
    use_case, catalog, _ = make_use_case(
        opportunity,
        assessment,
        (assertion,),
        provider_source_id,
    )

    with pytest.raises(InvariantViolation, match="exact approved profile revision"):
        await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment=unbound))

    catalog.opportunity_validation_assessments.add.assert_not_awaited()
    catalog.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_profile_revision_must_be_effective_at_assessment_time() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    use_case, catalog, _ = make_use_case(
        opportunity,
        assessment,
        (assertion,),
        provider_source_id,
    )
    catalog.opportunity_validation_profiles.get_approved_version.return_value = None

    with pytest.raises(InvariantViolation, match="approved and effective"):
        await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment=assessment))

    catalog.opportunity_validation_assessments.add.assert_not_awaited()
    catalog.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_assessment_field_flags_must_match_the_approved_profile() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    deadline = next(
        field for field in assessment.fields if field.field_path == "application.deadline"
    )
    tampered = replace(
        assessment,
        fields=tuple(
            replace(field, required=False) if field.field_path == deadline.field_path else field
            for field in assessment.fields
        ),
    )
    use_case, catalog, _ = make_use_case(
        opportunity,
        assessment,
        (assertion,),
        provider_source_id,
    )

    with pytest.raises(InvariantViolation, match="exactly match the approved profile"):
        await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment=tampered))

    catalog.opportunity_validation_assessments.add.assert_not_awaited()


@pytest.mark.asyncio
async def test_missing_canonical_version_prevents_persistence() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    missing_catalog = SimpleNamespace(
        opportunities=SimpleNamespace(
            get_version=AsyncMock(return_value=None),
            get_linked_source_item_version=AsyncMock(),
        ),
        source_items=SimpleNamespace(get_version=AsyncMock()),
        source_authorizations=SimpleNamespace(get_current=AsyncMock()),
        opportunity_validation_assessments=SimpleNamespace(add=AsyncMock()),
        commit=AsyncMock(),
    )
    assertions = SimpleNamespace(
        source_assertions=SimpleNamespace(
            list_assertions_by_ids=AsyncMock(return_value=(assertion,))
        )
    )
    use_case = PersistOpportunityValidationAssessment(
        catalog_unit_of_work=Context(missing_catalog),
        source_assertion_unit_of_work=Context(assertions),
    )

    with pytest.raises(ApplicationResourceNotFound, match="Canonical opportunity version"):
        await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment=assessment))

    missing_catalog.opportunity_validation_assessments.add.assert_not_awaited()
    missing_catalog.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_rule_set_category_must_match_the_canonical_opportunity() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    mismatched_assessment = replace(assessment, rule_set_category="grant")
    use_case, catalog, _ = make_use_case(opportunity, assessment, (assertion,), provider_source_id)

    with pytest.raises(InvariantViolation, match="rule set category"):
        await use_case.execute(
            PersistOpportunityValidationAssessmentCommand(assessment=mismatched_assessment)
        )

    catalog.opportunity_validation_assessments.add.assert_not_awaited()
    catalog.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_authority_must_be_explicitly_declared_for_exact_category_and_field() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    use_case, catalog, _ = make_use_case(
        opportunity,
        assessment,
        (assertion,),
        provider_source_id,
        grants=frozenset(),
    )

    with pytest.raises(InvariantViolation, match="current source-governance declaration"):
        await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment=assessment))

    catalog.opportunity_validation_assessments.add.assert_not_awaited()


@pytest.mark.asyncio
async def test_an_approved_acquisition_scope_does_not_create_field_authority() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    use_case, catalog, _ = make_use_case(
        opportunity,
        assessment,
        (assertion,),
        provider_source_id,
        grants=frozenset(),
    )

    with pytest.raises(InvariantViolation, match="current source-governance declaration"):
        await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment=assessment))

    catalog.opportunity_validation_assessments.add.assert_not_awaited()


@pytest.mark.asyncio
async def test_expired_governance_review_cannot_support_authoritative_evidence() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    use_case, catalog, _ = make_use_case(
        opportunity,
        assessment,
        (assertion,),
        provider_source_id,
        review_due_at=_NOW,
    )

    with pytest.raises(InvariantViolation, match="current source-governance declaration"):
        await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment=assessment))

    catalog.opportunity_validation_assessments.add.assert_not_awaited()


@pytest.mark.asyncio
async def test_non_approved_source_cannot_support_authoritative_evidence() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    use_case, catalog, _ = make_use_case(
        opportunity,
        assessment,
        (assertion,),
        provider_source_id,
        governance_status=GovernanceStatus.SUSPENDED,
    )

    with pytest.raises(InvariantViolation, match="current source-governance declaration"):
        await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment=assessment))

    catalog.opportunity_validation_assessments.add.assert_not_awaited()


@pytest.mark.asyncio
async def test_assertion_evidence_references_must_match_persisted_evidence() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    field = next(item for item in assessment.fields if item.field_path == "opportunity.title")
    tampered_field = replace(field, evidence_ids=(new_entity_id(),))
    tampered = replace(
        assessment,
        fields=tuple(
            tampered_field if item.field_path == field.field_path else item
            for item in assessment.fields
        ),
    )
    use_case, catalog, _ = make_use_case(opportunity, assessment, (assertion,), provider_source_id)

    with pytest.raises(InvariantViolation, match="do not match its extracted assertions"):
        await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment=tampered))

    catalog.opportunity_validation_assessments.add.assert_not_awaited()


@pytest.mark.asyncio
async def test_assertion_must_match_exact_source_version_in_opportunity_snapshot() -> None:
    opportunity, assessment, assertion, _, provider_source_id = make_evaluation()
    use_case, catalog, _ = make_use_case(
        opportunity,
        assessment,
        (assertion,),
        provider_source_id,
        linked_version=3,
    )

    with pytest.raises(InvariantViolation, match="source-item version captured"):
        await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment=assessment))

    catalog.opportunity_validation_assessments.add.assert_not_awaited()


@pytest.mark.asyncio
async def test_inferred_source_authority_cannot_bless_another_sources_explicit_claim() -> None:
    from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
        CanonicalOpportunity,
    )

    source_a = new_entity_id()
    source_b = new_entity_id()
    provider_a = new_entity_id()
    provider_b = new_entity_id()
    evidence_a = Evidence.capture(
        source_item_id=source_a,
        source_item_version=2,
        locator=EvidenceLocator(
            kind=EvidenceLocatorKind.JSON_POINTER,
            locator="/opportunity/title",
        ),
        observed_value="International research fellowship",
        at=_NOW,
    )
    assertion_a = ExtractedAssertion.create(
        source_item_id=source_a,
        source_item_version=2,
        field_path="opportunity.title",
        value="International research fellowship",
        status=AssertionStatus.EXPLICIT,
        evidence=(evidence_a,),
        confidence=Decimal("0.99"),
        analyzer_version="test-analyzer-v2",
        prompt_version="test-prompt-v2",
        schema_version="test-schema-v2",
        extracted_at=_NOW,
    )
    evidence_b = Evidence.capture(
        source_item_id=source_b,
        source_item_version=2,
        locator=EvidenceLocator(
            kind=EvidenceLocatorKind.JSON_POINTER,
            locator="/suggested/title",
        ),
        observed_value="International research fellowship",
        at=_NOW,
    )
    assertion_b = ExtractedAssertion.create(
        source_item_id=source_b,
        source_item_version=2,
        field_path="opportunity.title",
        value="International research fellowship",
        status=AssertionStatus.INFERRED,
        evidence=(evidence_b,),
        confidence=Decimal("0.92"),
        analyzer_version="test-analyzer-v2",
        prompt_version="test-prompt-v2",
        schema_version="test-schema-v2",
        extracted_at=_NOW,
        inference_rule="contextual_title_inference_v1",
    )
    source_assessments = (
        SourceFieldAssessment(
            source_item_id=source_a,
            source_item_version=2,
            analyzer_version="test-analyzer-v2",
            prompt_version="test-prompt-v2",
            schema_version="test-schema-v2",
            assessed_at=_NOW,
            assessment=FieldAssertionAssessment(
                field_path="opportunity.title",
                status=AssertionStatus.EXPLICIT,
                assertions=(assertion_a,),
            ),
        ),
        SourceFieldAssessment(
            source_item_id=source_b,
            source_item_version=2,
            analyzer_version="test-analyzer-v2",
            prompt_version="test-prompt-v2",
            schema_version="test-schema-v2",
            assessed_at=_NOW,
            assessment=FieldAssertionAssessment(
                field_path="opportunity.title",
                status=AssertionStatus.INFERRED,
                assertions=(assertion_b,),
            ),
        ),
    )
    opportunity = CanonicalOpportunity.create(
        title="International research fellowship",
        category="fellowship",
        source_item_ids=frozenset({source_a, source_b}),
        at=_NOW,
        organizer="Research Institute",
    )
    rule_set = OpportunityValidationRuleSet(
        category="fellowship",
        version="fellowship-v1",
        required_fields=("opportunity.title",),
        critical_fields=("opportunity.title",),
    )
    profile_draft = OpportunityValidationProfileRevision.create_draft(
        rule_set=rule_set,
        context_key="general",
        at=_NOW - timedelta(days=3),
        actor_reference="test-owner",
        reason="Create the inferred-evidence validation profile.",
    )
    profile_submitted = profile_draft.submit_for_review(
        at=_NOW - timedelta(days=2),
        actor_reference="test-owner",
        reason="Submit the inferred-evidence validation profile.",
    )
    approved_profile = profile_submitted.approve(
        at=_NOW - timedelta(days=1),
        actor_reference="test-owner",
        reason="Approve the inferred-evidence validation profile.",
    )
    assessment = OpportunityValidationPolicy.evaluate(
        opportunity_id=opportunity.opportunity_id,
        opportunity_version=opportunity.version.value,
        source_assessments=source_assessments,
        rule_set=rule_set,
        validation_profile=approved_profile,
        authoritative_source_item_ids_by_field={
            "opportunity.title": frozenset({source_b}),
        },
        evaluated_at=_NOW,
    )

    field = next(item for item in assessment.fields if item.field_path == "opportunity.title")
    assert field.status is AssertionStatus.EXPLICIT
    assert field.has_authoritative_explicit_evidence is False

    authorization_a = make_authorization_revision(provider_a, grants=frozenset())
    authorization_b = make_authorization_revision(
        provider_b,
        grants=frozenset({title_authority_grant()}),
    )
    provider_by_item = {source_a: provider_a, source_b: provider_b}
    source_items = SimpleNamespace(
        get_version=AsyncMock(
            side_effect=lambda item_id, version: SimpleNamespace(
                identity=SimpleNamespace(source_id=provider_by_item[item_id])
            )
        )
    )
    opportunities = SimpleNamespace(
        get_version=AsyncMock(return_value=opportunity),
        get_linked_source_item_version=AsyncMock(return_value=2),
    )
    source_authorizations = SimpleNamespace(
        get_current=AsyncMock(
            side_effect=lambda source_id, **kwargs: {
                provider_a: authorization_a,
                provider_b: authorization_b,
            }[source_id]
        )
    )
    validation_repository = SimpleNamespace(add=AsyncMock())
    profile_repository = SimpleNamespace(
        get_approved_version=AsyncMock(return_value=approved_profile)
    )
    catalog = SimpleNamespace(
        opportunities=opportunities,
        source_items=source_items,
        source_authorizations=source_authorizations,
        opportunity_validation_profiles=profile_repository,
        opportunity_validation_assessments=validation_repository,
        commit=AsyncMock(),
    )
    assertions = SimpleNamespace(
        source_assertions=SimpleNamespace(
            list_assertions_by_ids=AsyncMock(return_value=(assertion_a, assertion_b))
        )
    )
    use_case = PersistOpportunityValidationAssessment(
        catalog_unit_of_work=Context(catalog),
        source_assertion_unit_of_work=Context(assertions),
    )

    result = await use_case.execute(PersistOpportunityValidationAssessmentCommand(assessment))

    assert result.persisted is True
    catalog.source_authorizations.get_current.assert_awaited_once_with(provider_a, for_update=True)
    catalog.opportunity_validation_assessments.add.assert_awaited_once_with(assessment)
    catalog.commit.assert_awaited_once()
