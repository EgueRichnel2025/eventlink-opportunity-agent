"""Persistence mapping and SQL contract tests for validation assessment history."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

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
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.validation import (
    OpportunityValidationPolicy,
    OpportunityValidationProfileRevision,
    OpportunityValidationRuleSet,
    OpportunityValidationStatus,
)
from opportunity_agent.persistence.errors import PersistenceMappingError
from opportunity_agent.persistence.models import (
    Base,
    OpportunityValidationAssessmentModel,
)
from opportunity_agent.persistence.repositories.opportunity_validation_assessments import (
    SqlAlchemyOpportunityValidationAssessmentRepository,
    _assessment_from_model,
    _assessment_to_model,
)

_NOW = datetime(2026, 12, 27, 16, 0, tzinfo=UTC)


def make_assessment():
    source_item_id = new_entity_id()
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
    rule_set = OpportunityValidationRuleSet(
        category="research_funding",
        version="research-funding-v1",
        required_fields=("opportunity.title", "application.deadline"),
        critical_fields=("opportunity.title",),
    )
    draft = OpportunityValidationProfileRevision.create_draft(
        rule_set=rule_set,
        context_key="general",
        at=_NOW - timedelta(days=3),
        actor_reference="test-owner",
        reason="Create the assessment rule profile.",
    )
    submitted = draft.submit_for_review(
        at=_NOW - timedelta(days=2),
        actor_reference="test-owner",
        reason="Submit the assessment rule profile.",
    )
    profile = submitted.approve(
        at=_NOW - timedelta(days=1),
        actor_reference="test-owner",
        reason="Approve the assessment rule profile.",
    )
    assessment = OpportunityValidationPolicy.evaluate(
        opportunity_id=new_entity_id(),
        opportunity_version=4,
        source_assessments=(source_assessment,),
        rule_set=rule_set,
        validation_profile=profile,
        authoritative_source_item_ids_by_field={
            "opportunity.title": frozenset({source_item_id}),
        },
        evaluated_at=_NOW,
    )
    return assessment


def test_validation_assessment_table_has_version_fk_checks_and_indexes() -> None:
    table = Base.metadata.tables["opportunity_validation_assessments"]
    dialect = postgresql.dialect()
    ddl = str(CreateTable(table).compile(dialect=dialect))
    indexes = {
        index.name: str(CreateIndex(index).compile(dialect=dialect)) for index in table.indexes
    }

    assert "FOREIGN KEY(opportunity_id, opportunity_version)" in ddl
    assert "REFERENCES canonical_opportunity_versions (opportunity_id, version)" in ddl
    assert "CHECK (opportunity_version >= 1)" in ddl
    assert "CHECK (jsonb_typeof(fields_json) = 'array')" in ddl
    assert "CHECK (jsonb_typeof(reasons_json) = 'array')" in ddl
    assert "CHECK (status IN ('UNVERIFIED'" in ddl
    assert "rule_set_category TEXT NOT NULL" in ddl
    assert "rule_set_version TEXT NOT NULL" in ddl
    assert "validation_profile_id UUID" in ddl
    assert "FOREIGN KEY(validation_profile_id, validation_profile_revision)" in ddl
    assert "ck_opp_validation_assessments_profile_binding" in ddl
    assert "ix_opportunity_validation_assessments_opportunity_history" in indexes
    assert "ix_opportunity_validation_assessments_status_evaluated" in indexes


def test_validation_assessment_json_round_trip_preserves_all_proof_references() -> None:
    assessment = make_assessment()

    model = _assessment_to_model(assessment)
    restored = _assessment_from_model(model)

    assert restored == assessment
    assert restored.status is OpportunityValidationStatus.PARTIALLY_VERIFIED
    assert restored.rule_set_category == "research_funding"
    assert restored.rule_set_version == "research-funding-v1"
    assert restored.validation_profile_id == assessment.validation_profile_id
    assert restored.validation_profile_revision == assessment.validation_profile_revision
    assert restored.validation_profile_context_key == "general"
    title = next(item for item in restored.fields if item.field_path == "opportunity.title")
    assert title.has_authoritative_explicit_evidence is True
    assert len(title.source_item_ids) == 1
    assert len(title.assertion_ids) == 1
    assert len(title.evidence_ids) == 1


@pytest.mark.parametrize(
    "mutate",
    [
        lambda model: setattr(model, "fields_json", {}),
        lambda model: setattr(model, "reasons_json", "not-an-array"),
        lambda model: setattr(model, "status", "TRUSTED"),
        lambda model: setattr(model, "policy_version", ""),
        lambda model: setattr(model, "validation_profile_revision", None),
    ],
)
def test_invalid_stored_assessment_is_rejected(mutate) -> None:
    model = _assessment_to_model(make_assessment())
    mutate(model)

    with pytest.raises(PersistenceMappingError):
        _assessment_from_model(model)


def test_unknown_or_missing_field_payload_keys_are_rejected() -> None:
    model = _assessment_to_model(make_assessment())
    model.fields_json[0]["unreviewed_extra"] = "must not be ignored"

    with pytest.raises(PersistenceMappingError, match="invalid shape"):
        _assessment_from_model(model)


@pytest.mark.asyncio
async def test_repository_add_flushes_one_immutable_row() -> None:
    added = []
    flush_calls = 0

    async def flush():
        nonlocal flush_calls
        flush_calls += 1

    session = SimpleNamespace(add=lambda item: added.append(item), flush=flush)
    repository = SqlAlchemyOpportunityValidationAssessmentRepository(session)
    assessment = make_assessment()

    await repository.add(assessment)

    assert len(added) == 1
    assert isinstance(added[0], OpportunityValidationAssessmentModel)
    assert added[0].assessment_id == assessment.assessment_id
    assert added[0].fields_json
    assert added[0].validation_profile_id == assessment.validation_profile_id
    assert added[0].validation_profile_revision == assessment.validation_profile_revision
    assert flush_calls == 1


@pytest.mark.asyncio
async def test_repository_list_uses_version_filter_and_stable_newest_order() -> None:
    class Scalars:
        def all(self):
            return [model]

    class Result:
        def scalars(self):
            return Scalars()

    class Session:
        statement = None

        async def execute(self, statement):
            self.statement = statement
            return Result()

    session = Session()
    assessment = make_assessment()
    model = _assessment_to_model(assessment)
    repository = SqlAlchemyOpportunityValidationAssessmentRepository(session)

    restored = await repository.list_for_opportunity(
        assessment.opportunity_id,
        opportunity_version=assessment.opportunity_version,
        limit=10,
        offset=5,
    )

    assert restored == (assessment,)
    sql = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "opportunity_validation_assessments.opportunity_version =" in sql
    assert "ORDER BY opportunity_validation_assessments.evaluated_at DESC" in sql
    assert "LIMIT" in sql
    assert "OFFSET" in sql


def test_legacy_assessment_without_profile_binding_remains_readable() -> None:
    assessment = make_assessment()
    legacy = replace(
        assessment,
        validation_profile_id=None,
        validation_profile_revision=None,
        validation_profile_context_key=None,
    )

    restored = _assessment_from_model(_assessment_to_model(legacy))

    assert restored.validation_profile_id is None
    assert restored.validation_profile_revision is None
    assert restored.validation_profile_context_key is None
