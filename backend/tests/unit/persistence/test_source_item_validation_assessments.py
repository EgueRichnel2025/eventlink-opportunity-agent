"""Persistence tests for immutable per-Source-Item validation decisions."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.validation.entities.opportunity_validation_assessment import (
    OpportunityFieldEvidenceAssessment,
)
from opportunity_agent.domain.validation.entities.source_item_validation_assessment import (
    SourceItemValidationAssessment,
)
from opportunity_agent.domain.validation.value_objects.source_item_validation_status import (
    SourceItemValidationStatus,
)
from opportunity_agent.persistence.errors import (
    PersistenceMappingError,
    SourceItemValidationIdempotencyConflict,
)
from opportunity_agent.persistence.models import Base, SourceItemValidationAssessmentModel
from opportunity_agent.persistence.repositories.source_item_validation_assessments import (
    SqlAlchemySourceItemValidationAssessmentRepository,
    _assessment_from_model,
    _assessment_to_model,
    _field_from_json,
)

_NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)


def _assessment(
    *,
    status: SourceItemValidationStatus = SourceItemValidationStatus.NO_APPROVED_PROFILE,
    evaluation_key: str = "a" * 64,
) -> SourceItemValidationAssessment:
    source_item_id = new_entity_id()
    if status is SourceItemValidationStatus.NO_APPROVED_PROFILE:
        fields = ()
        reasons = ("no_approved_profile",)
        profile_id = None
        profile_revision = None
        profile_version = None
    else:
        fields = (
            OpportunityFieldEvidenceAssessment(
                field_path="opportunity.title",
                status=AssertionStatus.EXPLICIT,
                required=True,
                critical=True,
                source_item_ids=(source_item_id,),
                assertion_ids=(new_entity_id(),),
                evidence_ids=(new_entity_id(),),
                has_authoritative_explicit_evidence=True,
            ),
        )
        reasons = ()
        profile_id = new_entity_id()
        profile_revision = 3
        profile_version = "scholarship-v1"
    return SourceItemValidationAssessment.create(
        source_item_id=source_item_id,
        source_id=new_entity_id(),
        source_item_version=2,
        candidate_category="scholarship",
        context_key="general",
        status=status,
        policy_version="source-item-evidence-validation-v1",
        analyzer_version="extractor-v1",
        prompt_version="prompt-v1",
        schema_version="schema-v1",
        source_authorization_version=4,
        validation_profile_id=profile_id,
        validation_profile_revision=profile_revision,
        validation_profile_version=profile_version,
        evaluated_at=_NOW,
        evaluation_key=evaluation_key,
        fields=fields,
        reasons=reasons,
    )


def _existing_model(
    assessment: SourceItemValidationAssessment,
) -> SourceItemValidationAssessmentModel:
    model = _assessment_to_model(assessment)
    model.evaluated_at = assessment.evaluated_at
    return model


class _ScalarResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def scalar_one(self):
        return self.value

    def scalars(self):
        return SimpleNamespace(all=lambda: self.value)


@pytest.mark.parametrize(
    "status",
    [
        SourceItemValidationStatus.NO_APPROVED_PROFILE,
        SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION,
    ],
)
def test_source_item_assessment_json_round_trip_preserves_profile_and_evidence(status) -> None:
    assessment = _assessment(status=status)

    restored = _assessment_from_model(_assessment_to_model(assessment))

    assert restored == assessment
    assert restored.source_item_id == assessment.source_item_id
    assert restored.source_id == assessment.source_id
    assert restored.source_item_version == 2
    assert restored.validation_profile_id == assessment.validation_profile_id
    assert restored.validation_profile_revision == assessment.validation_profile_revision
    assert restored.fields == assessment.fields
    assert restored.reasons == assessment.reasons


def test_source_item_validation_table_has_no_canonical_opportunity_dependency() -> None:
    table = Base.metadata.tables["source_item_validation_assessments"]
    dialect = postgresql.dialect()
    ddl = str(CreateTable(table).compile(dialect=dialect))
    index_ddl = {
        index.name: str(CreateIndex(index).compile(dialect=dialect)) for index in table.indexes
    }

    assert "FOREIGN KEY(source_item_id, source_item_version)" in ddl
    assert "FOREIGN KEY(source_id, source_authorization_version)" in ddl
    assert "FOREIGN KEY(validation_profile_id, validation_profile_revision)" in ddl
    assert "UNIQUE (evaluation_key)" in ddl
    assert "ck_source_item_validation_no_profile_shape" in ddl
    assert "ck_source_item_validation_accepted_reasons_empty" in ddl
    assert "canonical_opportunities" not in ddl
    assert "uq_source_item_validation_evaluation_key" not in index_ddl
    assert "ix_source_item_validation_source_history" in index_ddl


def test_mapper_rejects_malformed_field_json() -> None:
    with pytest.raises(PersistenceMappingError, match="field must be an object"):
        _field_from_json("not-an-object")


def test_mapper_rejects_extra_json_properties() -> None:
    payload = {
        "field_path": "opportunity.title",
        "status": "explicit",
        "required": True,
        "critical": True,
        "source_item_ids": [str(uuid4())],
        "assertion_ids": [str(uuid4())],
        "evidence_ids": [str(uuid4())],
        "has_authoritative_explicit_evidence": True,
        "reason": None,
        "unexpected": "ignored?",
    }

    with pytest.raises(PersistenceMappingError, match="invalid shape"):
        _field_from_json(payload)


@pytest.mark.asyncio
async def test_repository_add_or_get_appends_only_one_new_evaluation() -> None:
    added = []
    flush_calls = 0
    calls = 0

    async def execute(statement, params=None):
        nonlocal calls
        calls += 1
        if calls == 1:  # advisory transaction lock
            return _ScalarResult(None)
        return _ScalarResult(None)

    async def flush():
        nonlocal flush_calls
        flush_calls += 1

    assessment = _assessment()
    session = SimpleNamespace(
        execute=execute,
        add=lambda item: added.append(item),
        flush=flush,
    )
    repository = SqlAlchemySourceItemValidationAssessmentRepository(session)

    persisted, created = await repository.add_or_get(assessment)

    assert persisted == assessment
    assert created is True
    assert len(added) == 1
    assert isinstance(added[0], SourceItemValidationAssessmentModel)
    assert added[0].evaluation_key == assessment.evaluation_key
    assert flush_calls == 1
    assert calls == 2


@pytest.mark.asyncio
async def test_repository_add_or_get_returns_existing_for_idempotent_retry() -> None:
    existing = _assessment(status=SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION)
    model = _existing_model(existing)
    calls = 0

    async def execute(statement, params=None):
        nonlocal calls
        calls += 1
        return _ScalarResult(None if calls == 1 else model)

    async def flush():
        raise AssertionError("idempotent retry must not append another row")

    session = SimpleNamespace(execute=execute, add=SimpleNamespace(), flush=flush)
    repository = SqlAlchemySourceItemValidationAssessmentRepository(session)
    retry = replace(
        existing, assessment_id=new_entity_id(), evaluated_at=_NOW + timedelta(minutes=3)
    )

    persisted, created = await repository.add_or_get(retry)

    assert persisted == existing
    assert created is False
    assert calls == 2


@pytest.mark.asyncio
async def test_repository_rejects_same_key_with_different_decision_payload() -> None:
    existing = _assessment(status=SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION)
    model = _existing_model(existing)
    calls = 0

    async def execute(statement, params=None):
        nonlocal calls
        calls += 1
        return _ScalarResult(None if calls == 1 else model)

    async def flush():
        raise AssertionError("conflicting idempotency key must not be inserted")

    session = SimpleNamespace(execute=execute, add=SimpleNamespace(), flush=flush)
    repository = SqlAlchemySourceItemValidationAssessmentRepository(session)
    different = replace(
        existing,
        assessment_id=new_entity_id(),
        reasons=("different_reason",),
        status=SourceItemValidationStatus.NEEDS_REVIEW,
    )

    with pytest.raises(SourceItemValidationIdempotencyConflict):
        await repository.add_or_get(different)


@pytest.mark.asyncio
async def test_repository_lists_history_for_exact_source_item_version() -> None:
    first = _assessment(evaluation_key="1" * 64)
    second = replace(
        first,
        assessment_id=new_entity_id(),
        evaluation_key="2" * 64,
        evaluated_at=_NOW + timedelta(minutes=1),
        source_authorization_version=5,
    )
    models = (_existing_model(second), _existing_model(first))
    calls = 0

    async def execute(statement, params=None):
        nonlocal calls
        calls += 1
        if calls == 1:
            return _ScalarResult(2)
        return _ScalarResult(models)

    repository = SqlAlchemySourceItemValidationAssessmentRepository(
        SimpleNamespace(execute=execute)
    )

    items, total = await repository.list_for_source_item(
        first.source_item_id,
        first.source_item_version,
        limit=10,
        offset=0,
    )

    assert total == 2
    assert items == (second, first)
    assert calls == 2


def test_profiled_assessment_requires_profile_identity_and_revision() -> None:
    assessment = _assessment(status=SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION)

    with pytest.raises(InvariantViolation, match="exact profile revision"):
        replace(
            assessment,
            validation_profile_id=None,
            validation_profile_revision=None,
            validation_profile_version=None,
        )
