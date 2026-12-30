"""Persistence mapping and SQL contract tests for validation-profile governance."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import AddConstraint, CreateIndex, CreateTable

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation import (
    OpportunityValidationProfileRevision,
    OpportunityValidationRuleSet,
)
from opportunity_agent.persistence.errors import (
    PersistenceConcurrencyConflict,
    PersistenceMappingError,
    PersistenceResourceNotFound,
)
from opportunity_agent.persistence.models import (
    Base,
    OpportunityValidationProfileModel,
    OpportunityValidationProfileRevisionModel,
)
from opportunity_agent.persistence.repositories.opportunity_validation_profiles import (
    SqlAlchemyOpportunityValidationProfileRepository,
    _field_paths_from_json,
    _field_paths_to_json,
    _profile_revision_to_model,
    opportunity_validation_profile_revision_from_models,
)

_NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)


def _rule_set(version: str = "scholarship-v1") -> OpportunityValidationRuleSet:
    return OpportunityValidationRuleSet(
        category="scholarship",
        version=version,
        required_fields=("opportunity.title", "application.url"),
        critical_fields=("opportunity.title",),
    )


def _draft() -> OpportunityValidationProfileRevision:
    return OpportunityValidationProfileRevision.create_draft(
        rule_set=_rule_set(),
        context_key="general",
        at=_NOW,
        actor_reference="project-owner",
        reason="Create initial validation profile draft.",
    )


def _submitted() -> OpportunityValidationProfileRevision:
    return _draft().submit_for_review(
        at=_NOW + timedelta(minutes=1),
        actor_reference="project-owner",
        reason="Submit profile for approval.",
    )


def _approved() -> OpportunityValidationProfileRevision:
    submitted = _submitted()
    return submitted.approve(
        at=_NOW + timedelta(minutes=2),
        actor_reference="project-owner",
        reason="Approve reviewed validation profile.",
    )


def _models_for(revision: OpportunityValidationProfileRevision):
    aggregate = OpportunityValidationProfileModel(
        profile_id=revision.profile_id,
        category=revision.rule_set.category,
        profile_version=revision.rule_set.version,
        context_key=revision.context_key,
        current_revision=revision.revision,
        current_status=revision.status.value,
        created_at=_NOW,
    )
    version = _profile_revision_to_model(revision)
    return aggregate, version


def test_profile_registry_tables_have_constraints_foreign_keys_and_indexes() -> None:
    registry = Base.metadata.tables["opportunity_validation_profiles"]
    revisions = Base.metadata.tables["opportunity_validation_profile_revisions"]
    dialect = postgresql.dialect()
    registry_ddl = str(CreateTable(registry).compile(dialect=dialect))
    revision_ddl = str(CreateTable(revisions).compile(dialect=dialect))
    indexes = {
        index.name: str(CreateIndex(index).compile(dialect=dialect))
        for table in (registry, revisions)
        for index in table.indexes
    }

    current_pointer_fk = next(
        constraint
        for constraint in registry.foreign_key_constraints
        if constraint.name == "fk_opportunity_validation_profiles_current_revision"
    )
    fk_ddl = str(AddConstraint(current_pointer_fk).compile(dialect=dialect))
    assert "FOREIGN KEY(profile_id, current_revision, current_status)" in fk_ddl
    assert "DEFERRABLE INITIALLY DEFERRED" in fk_ddl
    assert "uq_opportunity_validation_profiles_category_context_version" in registry_ddl
    assert "FOREIGN KEY(profile_id)" in revision_ddl
    assert "jsonb_typeof(required_fields) = 'array'" in revision_ddl
    assert "critical_fields <@ required_fields" in revision_ddl
    assert "reviewed_at IS NOT NULL" in revision_ddl
    assert "uq_opportunity_validation_profiles_approved_category_context" in indexes
    assert (
        "WHERE current_status = 'APPROVED'"
        in indexes["uq_opportunity_validation_profiles_approved_category_context"]
    )
    assert "ix_opp_val_profile_revs_history" in indexes


def test_profile_revision_json_round_trip_is_lossless() -> None:
    revision = _approved()
    aggregate, version = _models_for(revision)

    restored = opportunity_validation_profile_revision_from_models(aggregate, version)

    assert restored == revision
    assert restored.rule_set.required_fields == (
        "opportunity.title",
        "application.url",
    )
    assert restored.rule_set.critical_fields == ("opportunity.title",)
    assert restored.reviewed_at == revision.reviewed_at


def test_profile_model_serialization_preserves_field_order() -> None:
    revision = _draft()

    model = _profile_revision_to_model(revision)

    assert model.required_fields == ["opportunity.title", "application.url"]
    assert model.critical_fields == ["opportunity.title"]
    assert _field_paths_to_json(revision.rule_set.required_fields) == model.required_fields
    assert _field_paths_from_json(model.required_fields, field_name="required_fields") == (
        revision.rule_set.required_fields
    )


@pytest.mark.parametrize("payload", [{}, "not-an-array", ["opportunity.title", 7]])
def test_malformed_field_path_json_is_rejected(payload: object) -> None:
    with pytest.raises(PersistenceMappingError, match="string array"):
        _field_paths_from_json(payload, field_name="required_fields")


def test_invalid_stored_rule_fields_are_rejected_by_domain_mapping() -> None:
    aggregate, version = _models_for(_draft())
    version.required_fields = ["not a dotted path"]

    with pytest.raises(PersistenceMappingError, match="cannot be reconstructed"):
        opportunity_validation_profile_revision_from_models(aggregate, version)


def test_mapper_rejects_aggregate_pointer_that_precedes_revision() -> None:
    aggregate, version = _models_for(_draft())
    aggregate.current_revision = 0

    with pytest.raises(PersistenceMappingError, match="precedes its history"):
        opportunity_validation_profile_revision_from_models(aggregate, version)


@pytest.mark.asyncio
async def test_repository_get_approved_uses_current_approval_and_effective_review_time() -> None:
    revision = _approved()
    aggregate, version = _models_for(revision)

    class Result:
        def all(self):
            return [(aggregate, version)]

    class Session:
        statement = None

        async def execute(self, statement):
            self.statement = statement
            return Result()

    session = Session()
    repository = SqlAlchemyOpportunityValidationProfileRepository(session)
    restored = await repository.get_approved(
        category=" SCHOLARSHIP ",
        context_key=" GENERAL ",
        at=_NOW + timedelta(minutes=3),
        for_update=True,
    )

    assert restored == revision
    compiled = session.statement.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"literal_binds": True},
    )
    sql = str(compiled)
    assert "opportunity_validation_profiles.category = 'scholarship'" in sql
    assert "opportunity_validation_profiles.context_key = 'general'" in sql
    assert "opportunity_validation_profiles.current_status = 'APPROVED'" in sql
    assert "opportunity_validation_profile_revisions.reviewed_at <= " in sql
    assert "FOR UPDATE OF opportunity_validation_profiles" in sql


@pytest.mark.asyncio
async def test_get_approved_rejects_naive_timestamp() -> None:
    repository = SqlAlchemyOpportunityValidationProfileRepository(SimpleNamespace())

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        await repository.get_approved(
            category="scholarship",
            context_key="general",
            at=datetime(2026, 12, 27, 12, 0),
        )


@pytest.mark.asyncio
async def test_repository_resolves_historical_approved_profile_revision_at_evaluation_time() -> (
    None
):
    revision = _approved()
    aggregate, version = _models_for(revision)

    class Result:
        def one_or_none(self):
            return aggregate, version

    class Session:
        statement = None

        async def execute(self, statement):
            self.statement = statement
            return Result()

    session = Session()
    repository = SqlAlchemyOpportunityValidationProfileRepository(session)
    restored = await repository.get_approved_version(
        revision.profile_id,
        revision.revision,
        at=_NOW + timedelta(minutes=10),
        for_update=True,
    )

    assert restored == revision
    sql = str(
        session.statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "opportunity_validation_profile_revisions.revision =" in sql
    assert "opportunity_validation_profile_revisions.status = 'APPROVED'" in sql
    assert "opportunity_validation_profile_revisions.reviewed_at <=" in sql
    assert "opportunity_validation_profile_revisions.recorded_at <=" in sql
    assert "NOT (EXISTS" in sql
    assert "opportunity_validation_profile_revisions.recorded_at <=" in sql
    assert "FOR UPDATE" in sql


@pytest.mark.asyncio
async def test_historical_profile_lookup_rejects_naive_evaluation_timestamp() -> None:
    repository = SqlAlchemyOpportunityValidationProfileRepository(SimpleNamespace())

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        await repository.get_approved_version(
            EntityId(uuid4()),
            3,
            at=datetime(2026, 12, 27, 12, 0),
        )


@pytest.mark.asyncio
async def test_repository_get_current_uses_lock_for_update() -> None:
    revision = _draft()
    aggregate, version = _models_for(revision)

    class Result:
        def one_or_none(self):
            return aggregate, version

    class Session:
        statement = None

        async def execute(self, statement):
            self.statement = statement
            return Result()

    session = Session()
    repository = SqlAlchemyOpportunityValidationProfileRepository(session)
    restored = await repository.get_current(revision.profile_id, for_update=True)

    assert restored == revision
    sql = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in sql


@pytest.mark.asyncio
async def test_repository_add_initial_accepts_only_revision_one_draft() -> None:
    added = []
    flush_calls = 0

    class Result:
        def scalar_one_or_none(self):
            return None

    async def execute(statement):
        return Result()

    async def flush():
        nonlocal flush_calls
        flush_calls += 1

    session = SimpleNamespace(
        execute=execute,
        add=lambda item: added.append(item),
        flush=flush,
    )
    repository = SqlAlchemyOpportunityValidationProfileRepository(session)
    draft = _draft()

    await repository.add_initial(draft)

    assert len(added) == 2
    assert isinstance(added[0], OpportunityValidationProfileModel)
    assert isinstance(added[1], OpportunityValidationProfileRevisionModel)
    assert added[0].current_status == "DRAFT"
    assert added[0].current_revision == 1
    assert added[1].status == "DRAFT"
    assert flush_calls == 2


@pytest.mark.asyncio
async def test_repository_add_initial_rejects_approved_revision() -> None:
    repository = SqlAlchemyOpportunityValidationProfileRepository(SimpleNamespace())

    with pytest.raises(InvariantViolation, match="revision-one DRAFT"):
        await repository.add_initial(_approved())


@pytest.mark.asyncio
async def test_repository_add_revision_uses_compare_and_swap_and_appends_history() -> None:
    draft = _draft()
    submitted = draft.submit_for_review(
        at=_NOW + timedelta(minutes=1),
        actor_reference="project-owner",
        reason="Submit for review.",
    )
    aggregate, version = _models_for(draft)
    added = []
    flush_calls = 0
    execute_calls = 0

    class LockResult:
        def scalar_one_or_none(self):
            return aggregate

    class CurrentResult:
        def one_or_none(self):
            return aggregate, version

    async def execute(statement):
        nonlocal execute_calls
        execute_calls += 1
        return LockResult() if execute_calls == 1 else CurrentResult()

    async def flush():
        nonlocal flush_calls
        flush_calls += 1

    session = SimpleNamespace(
        execute=execute,
        add=lambda item: added.append(item),
        flush=flush,
    )
    repository = SqlAlchemyOpportunityValidationProfileRepository(session)

    await repository.add_revision(submitted, expected_previous_revision=1)

    assert aggregate.current_revision == 2
    assert aggregate.current_status == "IN_REVIEW"
    assert len(added) == 1
    assert isinstance(added[0], OpportunityValidationProfileRevisionModel)
    assert added[0].revision == 2
    assert added[0].status == "IN_REVIEW"
    assert execute_calls == 2
    assert flush_calls == 2


@pytest.mark.asyncio
async def test_repository_add_revision_rejects_stale_expected_revision() -> None:
    submitted = _submitted()
    aggregate, _ = _models_for(_draft())
    aggregate.current_revision = 2

    class Result:
        def scalar_one_or_none(self):
            return aggregate

    class Session:
        async def execute(self, statement):
            return Result()

    repository = SqlAlchemyOpportunityValidationProfileRepository(Session())

    with pytest.raises(PersistenceConcurrencyConflict):
        await repository.add_revision(submitted, expected_previous_revision=1)


@pytest.mark.asyncio
async def test_repository_revision_missing_profile_is_not_created_implicitly() -> None:
    submitted = _submitted()

    class Result:
        def scalar_one_or_none(self):
            return None

    class Session:
        async def execute(self, statement):
            return Result()

    repository = SqlAlchemyOpportunityValidationProfileRepository(Session())

    with pytest.raises(PersistenceResourceNotFound):
        await repository.add_revision(submitted, expected_previous_revision=1)
