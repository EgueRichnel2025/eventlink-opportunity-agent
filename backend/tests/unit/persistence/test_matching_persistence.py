"""Unit tests for PostgreSQL mappings, repository adapters and transaction lifecycle."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateIndex, CreateTable

from opportunity_agent.domain.matching.entities.cannot_link_constraint import (
    CannotLinkConstraint,
    ConstraintStatus,
)
from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)
from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)
from opportunity_agent.domain.matching.entities.opportunity_match_resolution_case import (
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.opportunity_match_evaluation_status import (
    OpportunityMatchEvaluationStatus,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.persistence.database import (
    DatabasePoolSettings,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.errors import (
    ActiveConstraintConflict,
    PersistenceConcurrencyConflict,
    PersistenceMappingError,
)
from opportunity_agent.persistence.models import (
    Base,
    CannotLinkConstraintModel,
    CannotLinkConstraintRevisionModel,
    MatchCandidateModel,
    OpportunityMatchDecisionModel,
)
from opportunity_agent.persistence.repositories.catalog import SqlAlchemySourceItemRepository
from opportunity_agent.persistence.repositories.matching import (
    SqlAlchemyCannotLinkConstraintRepository,
    SqlAlchemyMatchCandidateRepository,
    SqlAlchemyOpportunityMatchDecisionRepository,
    SqlAlchemyOpportunityMatchEvaluationRepository,
    SqlAlchemyOpportunityMatchResolutionCaseRepository,
    _basis_from_json,
    _basis_to_json,
    _candidate_from_model,
    _candidate_to_model,
    _constraint_from_rows,
    _decision_to_model,
    _evaluation_from_model,
    _evaluation_to_model,
    decision_from_model,
)
from opportunity_agent.persistence.repositories.source_assertions import (
    SqlAlchemySourceAssertionRepository,
)
from opportunity_agent.persistence.transactions import SqlAlchemyMatchingUnitOfWork

NOW = datetime(2026, 12, 14, 17, 30, tzinfo=UTC)


def make_basis(
    criterion: MatchCriterion = MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
) -> MatchBasis:
    return MatchBasis(
        criterion=criterion,
        assertion_ids=(new_entity_id(),),
        explanation=f"Audited assertion basis: {criterion.value}",
    )


def make_decision(
    outcome: MatchOutcome = MatchOutcome.DISTINCT_OPPORTUNITY,
    *,
    first=None,
    second=None,
    criterion: MatchCriterion = MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
    at: datetime = NOW,
) -> OpportunityMatchDecision:
    return OpportunityMatchDecision.create(
        opportunity_a_id=first or new_entity_id(),
        opportunity_b_id=second or new_entity_id(),
        outcome=outcome,
        basis=(make_basis(criterion),),
        rationale="A decision supported by stored source assertions.",
        decided_by="persistence-test",
        authority=DecisionAuthority.HUMAN_REVIEW,
        at=at,
        similarity_score=0.9876543210123457,
        cannot_link_constraints=(),
    )


def make_constraint_pair():
    decision = make_decision()
    constraint = CannotLinkConstraint.from_decision(
        decision,
        rationale="The source identifiers identify distinct occurrences.",
    )
    aggregate = CannotLinkConstraintModel(
        constraint_id=constraint.constraint_id,
        opportunity_a_id=constraint.opportunity_a_id,
        opportunity_b_id=constraint.opportunity_b_id,
        current_version=constraint.version,
        current_status=constraint.status.value,
    )
    revision = CannotLinkConstraintRevisionModel(
        revision_id=constraint.revision_id,
        constraint_id=constraint.constraint_id,
        version=constraint.version,
        status=constraint.status.value,
        source_decision_id=constraint.source_decision_id,
        rationale=constraint.rationale,
        recorded_at=constraint.recorded_at,
        previous_revision_id=None,
    )
    return constraint, aggregate, revision


def make_candidate() -> MatchCandidate:
    return MatchCandidate(
        source_item_id=new_entity_id(),
        source_item_version=4,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(7),
        retrieval_methods=frozenset(
            {
                CandidateRetrievalMethod.FULL_TEXT_SEARCH,
                CandidateRetrievalMethod.TRIGRAM_SIMILARITY,
            }
        ),
        retrieval_version="candidate-retrieval-v2",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.987654321012345678"),
    )


def make_evaluation(
    *,
    candidate: MatchCandidate | None = None,
    status: OpportunityMatchEvaluationStatus = OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
) -> OpportunityMatchEvaluation:
    return OpportunityMatchEvaluation.create(
        candidate=candidate or make_candidate(),
        status=status,
        suggested_outcome=(
            MatchOutcome.UNCERTAIN_MATCH
            if status is OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT
            else None
        ),
        basis=(
            (make_basis(MatchCriterion.UNRESOLVED_IDENTITY),)
            if status is OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT
            else ()
        ),
        rationale="The explicit identity assertions remain contradictory.",
        compared_source_item_count=2,
        evaluated_at=NOW,
    )


def test_postgres_metadata_compiles_all_matching_tables_and_partial_indexes() -> None:
    dialect = postgresql.dialect()
    tables = tuple(Base.metadata.tables.values())
    names = {table.name for table in tables}

    assert names == {
        "source_items",
        "source_item_versions",
        "source_item_observations",
        "source_authorizations",
        "source_authorization_versions",
        "source_operational_states",
        "source_discovery_cursors",
        "jobicy_listing_statuses",
        "jobicy_listing_status_history",
        "himalayas_listing_statuses",
        "himalayas_listing_status_history",
        "source_field_assessments",
        "extracted_assertions",
        "source_evidence",
        "extracted_assertion_evidence",
        "official_opportunity_page_reviews",
        "canonical_opportunities",
        "canonical_opportunity_versions",
        "canonical_opportunity_source_links",
        "match_candidates",
        "opportunity_match_decisions",
        "opportunity_match_evaluations",
        "opportunity_match_resolution_cases",
        "opportunity_match_resolution_case_revisions",
        "match_resolution_evidence_changes",
        "match_resolution_acquisition_attempts",
        "cannot_link_constraints",
        "cannot_link_constraint_revisions",
        "opportunity_page_verifications",
        "opportunity_page_review_decisions",
        "opportunity_validation_assessments",
        "opportunity_validation_profiles",
        "opportunity_validation_profile_revisions",
        "source_item_validation_assessments",
        "source_item_deduplication_decisions",
        "job_runs",
        "job_execution_events",
        "process_heartbeats",
    }

    ddl = {table.name: str(CreateTable(table).compile(dialect=dialect)) for table in tables}
    assert "JSONB" in ddl["opportunity_match_decisions"]
    assert "FOREIGN KEY(source_id)" in ddl["source_discovery_cursors"]
    assert "PRIMARY KEY (source_id, query_fingerprint)" in ddl["source_discovery_cursors"]
    assert "NUMERIC(20, 18)" in ddl["opportunity_match_decisions"]
    assert "NUMERIC(20, 18)" in ddl["match_candidates"]
    assert "evaluation_fingerprint" in ddl["opportunity_match_evaluations"]
    assert (
        "FOREIGN KEY(source_item_id, source_item_version)" in ddl["opportunity_match_evaluations"]
    )
    assert (
        "FOREIGN KEY(opportunity_id, opportunity_version)" in ddl["opportunity_match_evaluations"]
    )
    assert "UNIQUE (evaluation_fingerprint)" in ddl["opportunity_match_evaluations"]
    assert (
        "updated_at >= opened_at AND (closed_at IS NULL OR closed_at >= updated_at)"
        in ddl["opportunity_match_resolution_cases"]
    )
    assert (
        "UNIQUE (source_item_id, source_item_version, opportunity_id, opportunity_version)"
        in ddl["opportunity_match_resolution_cases"]
    )
    assert "FOREIGN KEY(source_decision_id)" in ddl["cannot_link_constraint_revisions"]
    assert (
        "FOREIGN KEY(source_item_id, source_item_version)"
        in ddl["source_item_deduplication_decisions"]
    )
    assert "FOREIGN KEY(validation_assessment_id)" in ddl["source_item_deduplication_decisions"]
    assert (
        "FOREIGN KEY(selected_opportunity_id, selected_opportunity_version)"
        in ddl["source_item_deduplication_decisions"]
    )
    assert "UNIQUE (evaluation_key)" in ddl["source_item_deduplication_decisions"]
    assert "FOREIGN KEY(source_item_id, source_item_version)" in ddl["match_candidates"]
    assert "FOREIGN KEY(opportunity_id, opportunity_version)" in ddl["match_candidates"]
    assert (
        "FOREIGN KEY(source_item_id, source_item_version)"
        in ddl["match_resolution_evidence_changes"]
    )
    assert (
        "processed_at IS NULL OR processed_at >= occurred_at"
        in ddl["match_resolution_evidence_changes"]
    )
    assert "FOREIGN KEY(case_id)" in ddl["match_resolution_acquisition_attempts"]
    assert (
        "UNIQUE (case_id, source_id, attempt_number)"
        in ddl["match_resolution_acquisition_attempts"]
    )
    assert "retry_at > completed_at" in ddl["match_resolution_acquisition_attempts"]
    assert "FOREIGN KEY(opportunity_a_id)" in ddl["opportunity_match_decisions"]
    assert "FOREIGN KEY(opportunity_b_id)" in ddl["opportunity_match_decisions"]
    assert "FOREIGN KEY(opportunity_a_id)" in ddl["cannot_link_constraints"]
    assert "FOREIGN KEY(opportunity_b_id)" in ddl["cannot_link_constraints"]
    assert (
        "FOREIGN KEY(constraint_id, previous_revision_id)"
        in ddl["cannot_link_constraint_revisions"]
    )
    current_pointer = next(
        constraint
        for constraint in Base.metadata.tables["cannot_link_constraints"].constraints
        if constraint.name == "fk_cannot_link_constraints_current_revision"
    )
    assert current_pointer.deferrable is True
    assert current_pointer.initially == "DEFERRED"
    assert [column.name for column in current_pointer.columns] == [
        "constraint_id",
        "current_version",
        "current_status",
    ]
    assert [element.column.name for element in current_pointer.elements] == [
        "constraint_id",
        "version",
        "status",
    ]

    index_ddl = [
        str(CreateIndex(index).compile(dialect=dialect))
        for table in tables
        for index in table.indexes
    ]
    assert any(
        "ix_match_resolution_evidence_changes_pending" in statement
        and "WHERE processed_at IS NULL" in statement
        for statement in index_ddl
    )
    assert any(
        "ix_match_resolution_acquisition_case_source_started" in statement
        for statement in index_ddl
    )
    assert any(
        "uq_cannot_link_constraints_active_pair" in statement
        and "WHERE current_status = 'active'" in statement
        for statement in index_ddl
    )


def test_match_basis_json_round_trip_preserves_assertion_ids_and_criteria() -> None:
    basis = (make_basis(), make_basis(MatchCriterion.EXPLICITLY_DISTINCT_DECLARATIONS))

    restored = _basis_from_json(_basis_to_json(basis))

    assert restored == basis


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        "not-an-array",
        [None],
        [{"criterion": "not-a-criterion", "assertion_ids": [], "explanation": "bad"}],
        [
            {
                "criterion": MatchCriterion.SAME_CANONICAL_EVENT_URL.value,
                "assertion_ids": "x",
                "explanation": "bad",
            }
        ],
        [
            {
                "criterion": MatchCriterion.SAME_CANONICAL_EVENT_URL.value,
                "assertion_ids": ["bad"],
                "explanation": "bad",
            }
        ],
    ],
)
def test_match_basis_json_mapping_rejects_malformed_persisted_payloads(invalid) -> None:
    with pytest.raises(PersistenceMappingError):
        _basis_from_json(invalid)


def test_decision_mapping_round_trip_revalidates_domain_object() -> None:
    decision = make_decision()
    model = _decision_to_model(decision)

    restored = decision_from_model(model)

    assert restored == decision
    assert model.basis[0]["criterion"] == decision.basis[0].criterion.value
    assert model.similarity_score == Decimal("0.9876543210123457")


def test_decision_repository_adds_append_only_row_and_flushes() -> None:
    session = SimpleNamespace(add=Mock(), flush=AsyncMock())
    repository = SqlAlchemyOpportunityMatchDecisionRepository(session)
    decision = make_decision()

    import asyncio

    asyncio.run(repository.add(decision))

    row = session.add.call_args.args[0]
    assert isinstance(row, OpportunityMatchDecisionModel)
    assert row.decision_id == decision.decision_id
    assert row.outcome == MatchOutcome.DISTINCT_OPPORTUNITY.value
    session.flush.assert_awaited_once()


def test_constraint_row_mapping_checks_aggregate_and_revision_consistency() -> None:
    constraint, aggregate, revision = make_constraint_pair()

    restored = _constraint_from_rows(aggregate, revision)

    assert restored == constraint

    aggregate.current_version = 2
    with pytest.raises(PersistenceMappingError, match="versions do not agree"):
        _constraint_from_rows(aggregate, revision)


@pytest.mark.asyncio
async def test_constraint_repository_lists_unordered_pair_and_maps_active_revision() -> None:
    constraint, aggregate, revision = make_constraint_pair()
    lock_result = SimpleNamespace()
    result = SimpleNamespace(all=Mock(return_value=[(aggregate, revision)]))
    session = SimpleNamespace(execute=AsyncMock(side_effect=[lock_result, result]))
    repository = SqlAlchemyCannotLinkConstraintRepository(session)

    rows = await repository.list_active_for_pair(
        constraint.opportunity_b_id,
        constraint.opportunity_a_id,
    )

    assert rows == (constraint,)
    lock_statement, lock_parameters = session.execute.call_args_list[0].args
    assert "pg_advisory_xact_lock" in str(lock_statement)
    assert lock_parameters["pair_key"] == (
        f"{constraint.opportunity_a_id.hex}:{constraint.opportunity_b_id.hex}"
    )
    statement = session.execute.call_args_list[1].args[0]
    compiled = str(statement.compile(dialect=postgresql.dialect()))
    assert "cannot_link_constraints.opportunity_a_id" in compiled
    assert "cannot_link_constraints.opportunity_b_id" in compiled
    assert "current_status" in compiled
    assert "current_version" in compiled


@pytest.mark.asyncio
async def test_constraint_repository_get_current_returns_released_or_active_revision() -> None:
    constraint, aggregate, revision = make_constraint_pair()
    result = SimpleNamespace(all=Mock(return_value=[(aggregate, revision)]))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemyCannotLinkConstraintRepository(session)

    restored = await repository.get_current(constraint.constraint_id)

    assert restored == constraint


@pytest.mark.asyncio
async def test_constraint_repository_add_initial_writes_aggregate_and_revision() -> None:
    constraint, _, _ = make_constraint_pair()
    session = SimpleNamespace(add=Mock(), execute=AsyncMock(), flush=AsyncMock())
    repository = SqlAlchemyCannotLinkConstraintRepository(session)

    await repository.add_initial(constraint)

    assert session.add.call_count == 2
    aggregate, revision = (call.args[0] for call in session.add.call_args_list)
    assert isinstance(aggregate, CannotLinkConstraintModel)
    assert isinstance(revision, CannotLinkConstraintRevisionModel)
    assert aggregate.current_status == ConstraintStatus.ACTIVE.value
    assert revision.previous_revision_id is None
    assert session.flush.await_count == 2
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_constraint_repository_initial_unique_violation_is_translated() -> None:
    constraint, _, _ = make_constraint_pair()
    violation = SimpleNamespace(
        diag=SimpleNamespace(constraint_name="uq_cannot_link_constraints_active_pair")
    )
    session = SimpleNamespace(
        add=Mock(),
        execute=AsyncMock(),
        flush=AsyncMock(side_effect=IntegrityError("insert", {}, violation)),
    )
    repository = SqlAlchemyCannotLinkConstraintRepository(session)

    with pytest.raises(ActiveConstraintConflict):
        await repository.add_initial(constraint)


@pytest.mark.asyncio
async def test_constraint_repository_does_not_misclassify_other_integrity_errors() -> None:
    constraint, _, _ = make_constraint_pair()
    violation = SimpleNamespace(
        diag=SimpleNamespace(constraint_name="fk_cannot_link_revisions_source_decision_id")
    )
    session = SimpleNamespace(
        add=Mock(),
        execute=AsyncMock(),
        flush=AsyncMock(side_effect=IntegrityError("insert", {}, violation)),
    )
    repository = SqlAlchemyCannotLinkConstraintRepository(session)

    with pytest.raises(IntegrityError):
        await repository.add_initial(constraint)


@pytest.mark.asyncio
async def test_constraint_repository_add_revision_locks_and_advances_current_aggregate() -> None:
    current, aggregate, current_revision = make_constraint_pair()
    reevaluation = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        first=current.opportunity_a_id,
        second=current.opportunity_b_id,
        criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
        at=NOW + timedelta(hours=1),
    )
    released = CannotLinkConstraint.release(
        current,
        reevaluation=reevaluation,
        rationale="A newer official reference proves a shared identity.",
        at=NOW + timedelta(hours=1),
    )

    locked_result = SimpleNamespace(scalar_one_or_none=Mock(return_value=aggregate))
    current_result = SimpleNamespace(all=Mock(return_value=[(aggregate, current_revision)]))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[locked_result, current_result]),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyCannotLinkConstraintRepository(session)

    await repository.add_revision(
        released,
        expected_previous_revision_id=current.revision_id,
    )

    assert aggregate.current_version == 2
    assert aggregate.current_status == ConstraintStatus.RELEASED.value
    inserted = session.add.call_args.args[0]
    assert isinstance(inserted, CannotLinkConstraintRevisionModel)
    assert inserted.previous_revision_id == current.revision_id
    assert inserted.status == ConstraintStatus.RELEASED.value
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_constraint_repository_add_revision_rejects_stale_expected_revision() -> None:
    current, aggregate, current_revision = make_constraint_pair()
    reevaluation = make_decision(
        MatchOutcome.SAME_OPPORTUNITY,
        first=current.opportunity_a_id,
        second=current.opportunity_b_id,
        criterion=MatchCriterion.SAME_CANONICAL_EVENT_URL,
        at=NOW + timedelta(hours=1),
    )
    released = CannotLinkConstraint.release(
        current,
        reevaluation=reevaluation,
        rationale="Shared canonical URL is now verified.",
        at=NOW + timedelta(hours=1),
    )
    locked_result = SimpleNamespace(scalar_one_or_none=Mock(return_value=aggregate))
    current_result = SimpleNamespace(all=Mock(return_value=[(aggregate, current_revision)]))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[locked_result, current_result]),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyCannotLinkConstraintRepository(session)

    with pytest.raises(PersistenceConcurrencyConflict):
        await repository.add_revision(
            released,
            expected_previous_revision_id=new_entity_id(),
        )

    session.add.assert_not_called()
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_match_candidate_repository_adds_append_only_observation() -> None:
    session = SimpleNamespace(add=Mock(), flush=AsyncMock())
    repository = SqlAlchemyMatchCandidateRepository(session)
    candidate = make_candidate()

    await repository.add(candidate)

    row = session.add.call_args.args[0]
    assert isinstance(row, MatchCandidateModel)
    assert row.candidate_id is not None
    assert row.source_item_id == candidate.source_item_id
    assert row.opportunity_version == candidate.opportunity_version.value
    assert row.retrieval_methods == sorted(method.value for method in candidate.retrieval_methods)
    assert row.retrieval_score == candidate.retrieval_score
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_match_candidate_repository_reads_and_reconstructs_observations() -> None:
    candidate = make_candidate()
    model = MatchCandidateModel(
        candidate_id=new_entity_id(),
        source_item_id=candidate.source_item_id,
        source_item_version=candidate.source_item_version,
        opportunity_id=candidate.opportunity_id,
        opportunity_version=candidate.opportunity_version.value,
        retrieval_methods=sorted(method.value for method in candidate.retrieval_methods),
        retrieval_version=candidate.retrieval_version,
        retrieved_at=candidate.retrieved_at,
        retrieval_score=candidate.retrieval_score,
    )
    scalars = SimpleNamespace(all=Mock(return_value=[model]))
    result = SimpleNamespace(scalars=Mock(return_value=scalars))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemyMatchCandidateRepository(session)

    rows = await repository.list_for_source_item(
        candidate.source_item_id,
        candidate.source_item_version,
    )

    assert rows == (candidate,)
    statement = session.execute.call_args.args[0]
    assert "match_candidates.source_item_version" in str(
        statement.compile(dialect=postgresql.dialect())
    )


@pytest.mark.asyncio
async def test_match_candidate_repository_pages_by_stable_candidate_uuid() -> None:
    first_id = new_entity_id()
    second_id = new_entity_id()
    candidate = make_candidate()
    rows = [
        MatchCandidateModel(
            candidate_id=candidate_id,
            source_item_id=candidate.source_item_id,
            source_item_version=candidate.source_item_version,
            opportunity_id=candidate.opportunity_id,
            opportunity_version=candidate.opportunity_version.value,
            retrieval_methods=sorted(method.value for method in candidate.retrieval_methods),
            retrieval_version=candidate.retrieval_version,
            retrieved_at=candidate.retrieved_at,
            retrieval_score=candidate.retrieval_score,
        )
        for candidate_id in (first_id, second_id)
    ]
    scalars = SimpleNamespace(all=Mock(return_value=rows))
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalars=Mock(return_value=scalars)))
    )
    repository = SqlAlchemyMatchCandidateRepository(session)

    page = await repository.list_page_after(first_id, limit=10)

    assert page == (
        (EntityId(rows[0].candidate_id), candidate),
        (EntityId(rows[1].candidate_id), candidate),
    )
    statement = session.execute.call_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    assert "match_candidates.candidate_id >" in str(compiled)
    assert "ORDER BY match_candidates.candidate_id ASC" in str(compiled)
    assert statement._limit_clause.value == 10

    latest_page = await repository.list_page_after(second_id, limit=5, newest_first=True)
    assert len(latest_page) == 2
    latest_statement = session.execute.call_args.args[0]
    latest_sql = str(latest_statement.compile(dialect=postgresql.dialect()))
    assert "match_candidates.candidate_id <" in latest_sql
    assert "ORDER BY match_candidates.candidate_id DESC" in latest_sql
    assert latest_statement._limit_clause.value == 5


@pytest.mark.asyncio
async def test_match_candidate_repository_rejects_invalid_maintenance_page_size() -> None:
    repository = SqlAlchemyMatchCandidateRepository(SimpleNamespace(execute=AsyncMock()))

    with pytest.raises(ValueError, match="between 1 and 100"):
        await repository.list_page_after(None, limit=101)


@pytest.mark.asyncio
async def test_candidate_mapping_rejects_unknown_retrieval_method() -> None:
    model = MatchCandidateModel(
        candidate_id=new_entity_id(),
        source_item_id=new_entity_id(),
        source_item_version=1,
        opportunity_id=new_entity_id(),
        opportunity_version=1,
        retrieval_methods=["unknown"],
        retrieval_version="candidate-v1",
        retrieved_at=NOW,
        retrieval_score=None,
    )

    with pytest.raises(PersistenceMappingError):
        _candidate_from_model(model)


def test_match_evaluation_row_round_trips_candidate_and_evidence() -> None:
    evaluation = make_evaluation()
    model = _evaluation_to_model(evaluation)
    restored = _evaluation_from_model(model)

    assert restored == evaluation
    assert model.evaluation_fingerprint == evaluation.fingerprint
    assert model.source_item_version == evaluation.candidate.source_item_version
    assert model.opportunity_version == evaluation.candidate.opportunity_version.value
    assert model.status == "internal_conflict"
    assert model.suggested_outcome == "uncertain_match"
    assert model.basis == _basis_to_json(evaluation.basis)


@pytest.mark.asyncio
async def test_resolution_case_repository_lists_ready_cases_with_a_bounded_query() -> None:
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(all=Mock(return_value=[])))
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    cases = await repository.list_ready_for_reevaluation(limit=25)

    assert cases == ()
    statement = session.execute.call_args.args[0]
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "ready_for_reevaluation" in compiled
    assert "opportunity_match_resolution_cases.updated_at" in compiled
    assert "LIMIT" in compiled


@pytest.mark.parametrize("limit", [0, -1, 101, True])
async def test_resolution_case_repository_rejects_invalid_ready_page_size(limit) -> None:
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(SimpleNamespace())
    with pytest.raises(ValueError, match="between 1 and 100"):
        await repository.list_ready_for_reevaluation(limit=limit)


@pytest.mark.asyncio
async def test_match_evaluation_repository_inserts_once_using_fingerprint_conflict_target() -> None:
    evaluation = make_evaluation()
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(
                scalar_one_or_none=Mock(return_value=evaluation.evaluation_id)
            )
        )
    )
    repository = SqlAlchemyOpportunityMatchEvaluationRepository(session)

    inserted = await repository.add_if_absent(evaluation)

    assert inserted is True
    statement = session.execute.call_args.args[0]
    compiled = str(statement.compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT (evaluation_fingerprint) DO NOTHING" in compiled
    assert "RETURNING opportunity_match_evaluations.evaluation_id" in compiled


@pytest.mark.asyncio
async def test_match_evaluation_repository_reports_duplicate_fingerprint_without_insert() -> None:
    evaluation = make_evaluation()
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=None)))
    )
    repository = SqlAlchemyOpportunityMatchEvaluationRepository(session)

    inserted = await repository.add_if_absent(evaluation)

    assert inserted is False
    assert session.execute.await_count == 1


@pytest.mark.asyncio
async def test_match_evaluation_repository_reads_and_reconstructs_by_fingerprint() -> None:
    evaluation = make_evaluation()
    model = _evaluation_to_model(evaluation)
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=model)))
    )
    repository = SqlAlchemyOpportunityMatchEvaluationRepository(session)

    restored = await repository.find_by_fingerprint(evaluation.fingerprint)

    assert restored == evaluation
    statement = session.execute.call_args.args[0]
    assert "opportunity_match_evaluations.evaluation_fingerprint" in str(
        statement.compile(dialect=postgresql.dialect())
    )


@pytest.mark.asyncio
async def test_match_evaluation_repository_loads_many_ids_in_requested_order() -> None:
    first = make_evaluation()
    second = replace(
        first,
        evaluation_id=new_entity_id(),
        evaluated_at=NOW + timedelta(seconds=5),
        rationale="A later historical evaluation with an updated explanation.",
    )
    models = [_evaluation_to_model(second), _evaluation_to_model(first)]
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(
                scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=models)))
            )
        )
    )
    repository = SqlAlchemyOpportunityMatchEvaluationRepository(session)

    restored = await repository.get_many_by_ids(
        (first.evaluation_id, second.evaluation_id, first.evaluation_id)
    )

    assert restored == (first, second, first)
    statement = session.execute.call_args.args[0]
    compiled = str(statement.compile(dialect=postgresql.dialect()))
    assert "opportunity_match_evaluations.evaluation_id IN" in compiled


@pytest.mark.asyncio
async def test_match_evaluation_repository_returns_empty_without_query_for_empty_ids() -> None:
    session = SimpleNamespace(execute=AsyncMock())
    repository = SqlAlchemyOpportunityMatchEvaluationRepository(session)

    assert await repository.get_many_by_ids(()) == ()
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_match_evaluation_repository_rejects_missing_historical_evaluation_id() -> None:
    evaluation = make_evaluation()
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(
                scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[])))
            )
        )
    )
    repository = SqlAlchemyOpportunityMatchEvaluationRepository(session)

    with pytest.raises(PersistenceMappingError, match="missing historical evaluation"):
        await repository.get_many_by_ids((evaluation.evaluation_id,))


def test_match_evaluation_mapping_rejects_unknown_status_and_malformed_basis() -> None:
    model = _evaluation_to_model(make_evaluation())
    model.status = "unknown"
    with pytest.raises(PersistenceMappingError):
        _evaluation_from_model(model)

    model = _evaluation_to_model(make_evaluation())
    model.basis = [{"criterion": "unrecognized", "assertion_ids": [], "explanation": "x"}]
    with pytest.raises(PersistenceMappingError):
        _evaluation_from_model(model)


def test_database_engine_requires_postgresql_psycopg_and_redacts_parameters() -> None:
    engine = create_postgres_async_engine("postgresql://user:password@localhost/opportunity_agent")
    try:
        assert engine.url.drivername == "postgresql+psycopg"
        assert engine.echo is False
        assert engine.sync_engine.hide_parameters is True
    finally:
        import asyncio

        asyncio.run(engine.dispose())

    with pytest.raises(ValueError, match="PostgreSQL Psycopg 3"):
        create_postgres_async_engine("sqlite+aiosqlite:///:memory:")


def test_database_pool_settings_validate_all_bounds() -> None:
    assert DatabasePoolSettings() == DatabasePoolSettings(5, 5, 30.0, 1800)
    with pytest.raises(ValueError, match="pool_size"):
        DatabasePoolSettings(pool_size=0)
    with pytest.raises(ValueError, match="max_overflow"):
        DatabasePoolSettings(max_overflow=-1)
    with pytest.raises(ValueError, match="timeout"):
        DatabasePoolSettings(pool_timeout_seconds=0)
    with pytest.raises(ValueError, match="timeout"):
        DatabasePoolSettings(pool_timeout_seconds=float("nan"))
    with pytest.raises(ValueError, match="timeout"):
        DatabasePoolSettings(pool_timeout_seconds=True)
    with pytest.raises(ValueError, match="recycle"):
        DatabasePoolSettings(pool_recycle_seconds=0)


@pytest.mark.asyncio
async def test_sqlalchemy_unit_of_work_commits_or_rolls_back_and_closes_session() -> None:
    session = SimpleNamespace(
        begin=AsyncMock(),
        commit=AsyncMock(),
        rollback=AsyncMock(),
        close=AsyncMock(),
    )
    factory = Mock(return_value=session)
    unit_of_work = SqlAlchemyMatchingUnitOfWork(factory)

    async with unit_of_work as transaction:
        assert isinstance(transaction.match_decisions, SqlAlchemyOpportunityMatchDecisionRepository)
        assert isinstance(
            transaction.cannot_link_constraints,
            SqlAlchemyCannotLinkConstraintRepository,
        )
        assert isinstance(transaction.match_candidates, SqlAlchemyMatchCandidateRepository)
        assert isinstance(
            transaction.match_evaluations,
            SqlAlchemyOpportunityMatchEvaluationRepository,
        )
        assert isinstance(
            transaction.match_resolution_cases,
            SqlAlchemyOpportunityMatchResolutionCaseRepository,
        )
        assert isinstance(transaction.source_assertions, SqlAlchemySourceAssertionRepository)
        assert isinstance(transaction.source_items, SqlAlchemySourceItemRepository)
        await transaction.commit()

    session.begin.assert_awaited_once()
    session.commit.assert_awaited_once()
    session.rollback.assert_not_awaited()
    session.close.assert_awaited_once()

    session2 = SimpleNamespace(
        begin=AsyncMock(),
        commit=AsyncMock(),
        rollback=AsyncMock(),
        close=AsyncMock(),
    )
    unit_of_work2 = SqlAlchemyMatchingUnitOfWork(Mock(return_value=session2))
    with pytest.raises(RuntimeError, match="simulated failure"):
        async with unit_of_work2:
            raise RuntimeError("simulated failure")

    session2.rollback.assert_awaited_once()
    session2.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_sqlalchemy_unit_of_work_rolls_back_without_explicit_commit() -> None:
    session = SimpleNamespace(
        begin=AsyncMock(),
        commit=AsyncMock(),
        rollback=AsyncMock(),
        close=AsyncMock(),
    )
    unit_of_work = SqlAlchemyMatchingUnitOfWork(Mock(return_value=session))

    async with unit_of_work:
        pass

    session.commit.assert_not_awaited()
    session.rollback.assert_awaited_once()
    session.close.assert_awaited_once()


def test_match_candidate_row_round_trips_retrieval_metadata() -> None:
    candidate = make_candidate()
    row = _candidate_to_model(candidate)
    restored = _candidate_from_model(row)

    assert restored == candidate
    assert row.candidate_id is not None
    assert row.retrieval_score == Decimal("0.987654321012345678")


@pytest.mark.asyncio
async def test_match_candidate_repository_appends_observation_without_deciding_identity() -> None:
    session = SimpleNamespace(add=Mock(), flush=AsyncMock())
    repository = SqlAlchemyMatchCandidateRepository(session)
    candidate = make_candidate()

    await repository.add(candidate)

    assert session.add.call_count == 1
    assert isinstance(session.add.call_args.args[0], MatchCandidateModel)
    session.flush.assert_awaited_once()


def test_match_candidate_row_rejects_unknown_retrieval_method() -> None:
    candidate = make_candidate()
    row = _candidate_to_model(candidate)
    row.retrieval_methods = ["unapproved-method"]

    with pytest.raises(PersistenceMappingError):
        _candidate_from_model(row)


@pytest.mark.asyncio
async def test_candidate_retrieval_maps_trigram_and_structured_signals() -> None:
    source_item_id = new_entity_id()
    source_opportunity_id = new_entity_id()
    candidate_opportunity_id = new_entity_id()
    rows = [
        SimpleNamespace(
            opportunity_id=candidate_opportunity_id,
            opportunity_version=3,
            retrieval_score=0.87654321,
            same_organizer=True,
            same_category=True,
        ),
        SimpleNamespace(
            opportunity_id=new_entity_id(),
            opportunity_version=1,
            retrieval_score=0.31,
            same_organizer=True,
            same_category=False,
        ),
    ]
    session = Mock()
    session.execute = AsyncMock(return_value=SimpleNamespace(all=lambda: rows))
    repository = SqlAlchemyMatchCandidateRepository(session)

    candidates = await repository.retrieve_for_opportunity(
        source_item_id=source_item_id,
        source_item_version=2,
        source_opportunity_id=source_opportunity_id,
        title="Research Fellowship for West African Students",
        category="FELLOWSHIP",
        organizer="Example Foundation",
        retrieved_at=NOW,
        retrieval_version="canonical-title-trigram-v1",
        similarity_threshold=Decimal("0.35"),
        limit=25,
    )

    assert len(candidates) == 2
    assert candidates[0].source_item_id == source_item_id
    assert candidates[0].source_item_version == 2
    assert candidates[0].opportunity_version == OpportunityVersion(3)
    assert candidates[0].retrieval_methods == frozenset(
        {
            CandidateRetrievalMethod.TRIGRAM_SIMILARITY,
            CandidateRetrievalMethod.STRUCTURED_FILTER,
        }
    )
    assert candidates[0].retrieval_score == Decimal("0.87654321")
    assert candidates[1].retrieval_methods == frozenset(
        {CandidateRetrievalMethod.STRUCTURED_FILTER}
    )
    assert candidates[1].retrieval_score is None

    statement = session.execute.await_args.args[0]
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert "similarity(" in sql
    assert "gin_trgm_ops" not in sql
    assert "canonical_opportunity_source_links" in sql
    assert "canonical_opportunities.current_version" in sql


@pytest.mark.asyncio
async def test_decision_repository_finds_equivalent_outcome_and_basis() -> None:
    decision = make_decision()
    stored = _decision_to_model(decision)
    lock_result = SimpleNamespace()
    query_result = SimpleNamespace(scalar_one_or_none=Mock(return_value=stored))
    session = Mock()
    session.execute = AsyncMock(side_effect=[lock_result, query_result])
    repository = SqlAlchemyOpportunityMatchDecisionRepository(session)

    found = await repository.find_equivalent(
        decision.opportunity_b_id,
        decision.opportunity_a_id,
        decision.outcome,
        decision.basis,
    )

    assert found == decision
    assert session.execute.await_count == 2
    statement = session.execute.await_args_list[1].args[0]
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert "opportunity_match_decisions.opportunity_a_id" in sql
    assert "opportunity_match_decisions.basis" in sql


@pytest.mark.asyncio
async def test_resolution_case_repository_deferral_locks_case_and_appends_fifo_revision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    evaluation = make_evaluation()
    opened = OpportunityMatchResolutionCase.open(
        evaluation,
        at=NOW + timedelta(seconds=1),
    )
    ready = opened.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=1),
        at=NOW + timedelta(minutes=2),
    )
    model = SimpleNamespace(case_id=ready.case_id)
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=model)))
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)
    load_case = AsyncMock(return_value=ready)
    save_transition = AsyncMock()
    monkeypatch.setattr(repository, "_load_case", load_case)
    monkeypatch.setattr(repository, "_save_transition", save_transition)

    deferred = await repository.defer_reevaluation(
        ready.case_id,
        at=NOW + timedelta(minutes=3),
    )

    assert deferred is not None
    assert deferred.status.value == "ready_for_reevaluation"
    assert deferred.revision == ready.revision + 1
    assert deferred.updated_at == NOW + timedelta(minutes=3)
    statement = session.execute.call_args.args[0]
    compiled = str(statement.compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in compiled
    save_transition.assert_awaited_once_with(
        ready,
        deferred,
        event_type="reevaluation_deferred",
        occurred_at=NOW + timedelta(minutes=3),
    )
