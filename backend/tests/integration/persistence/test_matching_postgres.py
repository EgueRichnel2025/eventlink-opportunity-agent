"""Real PostgreSQL lifecycle coverage, opt-in through a dedicated test database URL."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from alembic import command as alembic_command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url

from opportunity_agent.application.contracts.commands import (
    ApproveSourceCommand,
    CheckSourceConnectorHealthCommand,
    DiscoverSourceItemsCommand,
    EvaluateSourceUsageCommand,
    PersistNormalizedSourceItemCommand,
    RecordSourceOperationalStatusCommand,
    RegisterSourceCommand,
    SuspendSourceCommand,
)
from opportunity_agent.application.contracts.commands.record_opportunity_match_decision import (
    RecordOpportunityMatchDecisionCommand,
)
from opportunity_agent.application.contracts.results import SourceItemPersistenceDisposition
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.source_connectors import (
    CheckSourceConnectorHealth,
    DiscoverSourceItems,
)
from opportunity_agent.application.use_cases.source_governance import (
    EvaluateSourceUsage,
    ManageSourceGovernance,
    RecordSourceOperationalStatus,
)
from opportunity_agent.application.use_cases.source_item_ingestion import (
    PersistNormalizedSourceItem,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    RecordOpportunityMatchDecision,
)
from opportunity_agent.connectors.static_source_connector_registry import (
    StaticSourceConnectorRegistry,
)
from opportunity_agent.domain.matching.entities.cannot_link_constraint import (
    CannotLinkConstraint,
)
from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)
from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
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
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.shared.value_objects.language_code import LanguageCode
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
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)
from opportunity_agent.domain.source_items.entities.source_item import (
    CompletenessAssessment,
    SourceItem,
)
from opportunity_agent.domain.source_items.entities.source_item_observation import (
    SourceItemObservation,
)
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    SourceIdentity,
)
from opportunity_agent.domain.source_items.value_objects.source_provenance import (
    SourceProvenance,
)
from opportunity_agent.integrations.rss_feed_connector import RssFeedConnector
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.errors import (
    ActiveConstraintConflict,
    PersistenceConcurrencyConflict,
)
from opportunity_agent.persistence.transactions import (
    SqlAlchemyCatalogUnitOfWork,
    SqlAlchemyMatchingUnitOfWork,
)

NOW = datetime(2026, 12, 14, 17, 0, tzinfo=UTC)
BACKEND_ROOT = Path(__file__).resolve().parents[3]


async def _seed_catalogue_rows(
    engine,
    *,
    opportunity_ids: tuple[EntityId, ...],
    source_item_id: EntityId | None = None,
) -> None:
    """Create source/opportunity rows required by the matching foreign keys."""
    async with engine.begin() as connection:
        if source_item_id is not None:
            source_id = new_entity_id()
            await connection.execute(
                text(
                    "INSERT INTO source_items "
                    "(source_item_id, source_id, external_item_id, canonical_url, "
                    "current_version, created_at) "
                    "VALUES (:source_item_id, :source_id, :external_item_id, "
                    ":canonical_url, 1, :created_at)"
                ),
                {
                    "source_item_id": source_item_id,
                    "source_id": source_id,
                    "external_item_id": "integration-item-1",
                    "canonical_url": "https://integration.example/item/1",
                    "created_at": NOW,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO source_item_versions "
                    "(source_item_id, version, connector_id, original_url, retrieved_at, "
                    "content_fingerprint, completeness) "
                    "VALUES (:source_item_id, 1, 'integration-test', "
                    "'https://integration.example/item/1', :retrieved_at, :fingerprint, "
                    "CAST(:completeness AS jsonb))"
                ),
                {
                    "source_item_id": source_item_id,
                    "retrieved_at": NOW,
                    "fingerprint": "a" * 64,
                    "completeness": (
                        '{"missing_fields": [], "is_truncated": false, "limitations": []}'
                    ),
                },
            )

        await connection.execute(
            text(
                "INSERT INTO canonical_opportunities "
                "(opportunity_id, current_version, current_status, created_at) "
                "VALUES (:opportunity_id, 1, 'CANDIDATE', :created_at)"
            ),
            [{"opportunity_id": identifier, "created_at": NOW} for identifier in opportunity_ids],
        )
        await connection.execute(
            text(
                "INSERT INTO canonical_opportunity_versions "
                "(opportunity_id, version, status, title, category, updated_at) "
                "VALUES (:opportunity_id, 1, 'CANDIDATE', 'Integration fixture', "
                "'test', :updated_at)"
            ),
            [{"opportunity_id": identifier, "updated_at": NOW} for identifier in opportunity_ids],
        )
        if source_item_id is not None:
            await connection.execute(
                text(
                    "INSERT INTO canonical_opportunity_source_links "
                    "(opportunity_id, source_item_id, attached_in_version, "
                    "source_item_version, attached_at) "
                    "VALUES (:opportunity_id, :source_item_id, 1, 1, :attached_at)"
                ),
                {
                    "opportunity_id": opportunity_ids[0],
                    "source_item_id": source_item_id,
                    "attached_at": NOW,
                },
            )


async def _clean_dedicated_test_database(engine) -> None:
    """Clear catalogue/matching rows; this helper is allowed only for the _test DB."""
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE TABLE source_authorizations, source_items, "
                "canonical_opportunities CASCADE"
            )
        )


def make_source_item(*, title: str, external_item_id: str) -> SourceItem:
    source_id = new_entity_id()
    url = f"https://catalogue.integration.example/{external_item_id}"
    identity = SourceIdentity(
        source_id=source_id,
        external_item_id=external_item_id,
        canonical_url=url,
    )
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id="catalogue-integration-test",
        original_url=url,
        retrieved_at=NOW,
    )
    return SourceItem(
        source_item_id=new_entity_id(),
        identity=identity,
        provenance=provenance,
        content_fingerprint="a" * 64,
        retrieved_at=NOW,
        version=1,
        title=title,
        snippet="Integration test publication",
        normalized_text="Integration test source content.",
        author_label="Test publisher",
        raw_content_ref=None,
        content_type="text/html",
        language=LanguageCode("en"),
        published_at=None,
        source_updated_at=None,
        completeness=CompletenessAssessment(
            missing_fields=frozenset(),
            is_truncated=False,
            limitations=(),
        ),
    )


def make_basis(criterion: MatchCriterion) -> tuple[MatchBasis, ...]:
    return (
        MatchBasis(
            criterion=criterion,
            assertion_ids=(new_entity_id(),),
            explanation=f"PostgreSQL integration evidence: {criterion.value}",
        ),
    )


def make_decision(
    first: EntityId,
    second: EntityId,
    outcome: MatchOutcome,
    criterion: MatchCriterion,
    *,
    at: datetime = NOW,
) -> OpportunityMatchDecision:
    return OpportunityMatchDecision.create(
        opportunity_a_id=first,
        opportunity_b_id=second,
        outcome=outcome,
        basis=make_basis(criterion),
        rationale="Integration test decision derived from explicit source evidence.",
        decided_by="postgres-integration-test",
        authority=DecisionAuthority.HUMAN_REVIEW,
        at=at,
        cannot_link_constraints=(),
    )


@pytest.mark.asyncio
async def test_postgres_matching_constraints_candidates_and_audit_history() -> None:
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )

    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated database whose name ends in _test."
        )
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("PostgreSQL integration tests require the Psycopg 3 driver.")

    alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    serialized_url = url.render_as_string(hide_password=False)
    alembic_config.set_main_option("sqlalchemy.url", serialized_url.replace("%", "%%"))

    previous_migration_url = os.environ.get("EVENTLINK_DATABASE_URL")
    os.environ["EVENTLINK_DATABASE_URL"] = serialized_url
    try:
        await asyncio.to_thread(alembic_command.upgrade, alembic_config, "head")
    finally:
        if previous_migration_url is None:
            os.environ.pop("EVENTLINK_DATABASE_URL", None)
        else:
            os.environ["EVENTLINK_DATABASE_URL"] = previous_migration_url

    engine = create_postgres_async_engine(url)
    session_factory = create_async_session_factory(engine)
    unit_of_work = SqlAlchemyMatchingUnitOfWork(session_factory)

    first = new_entity_id()
    second = new_entity_id()
    third = new_entity_id()
    source_item_id = new_entity_id()
    first_decision = make_decision(
        first,
        second,
        MatchOutcome.DISTINCT_OPPORTUNITY,
        MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
    )
    first_constraint = CannotLinkConstraint.from_decision(
        first_decision,
        rationale="Two verified event identifiers differ.",
    )
    candidate = MatchCandidate(
        source_item_id=source_item_id,
        source_item_version=1,
        opportunity_id=third,
        opportunity_version=OpportunityVersion(1),
        retrieval_methods=frozenset(
            {
                CandidateRetrievalMethod.FULL_TEXT_SEARCH,
                CandidateRetrievalMethod.TRIGRAM_SIMILARITY,
            }
        ),
        retrieval_version="integration-retrieval-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.987654321012345678"),
    )

    evaluation = OpportunityMatchEvaluation.create(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=make_basis(MatchCriterion.UNRESOLVED_IDENTITY),
        rationale="The same source snapshot contains conflicting trusted identifiers.",
        compared_source_item_count=2,
        evaluated_at=NOW,
    )

    await _seed_catalogue_rows(
        engine,
        opportunity_ids=(first, second, third),
        source_item_id=source_item_id,
    )

    decision_ids: list[EntityId] = [first_decision.decision_id]
    constraint_ids: list[EntityId] = [first_constraint.constraint_id]
    revision_ids: list[EntityId] = [first_constraint.revision_id]
    try:
        async with unit_of_work as transaction:
            await transaction.match_decisions.add(first_decision)
            await transaction.cannot_link_constraints.add_initial(first_constraint)
            await transaction.match_candidates.add(candidate)
            assert await transaction.match_evaluations.add_if_absent(evaluation) is True
            opened_case = await transaction.match_resolution_cases.synchronize(
                evaluation,
                occurred_at=NOW + timedelta(seconds=1),
                closure_rationale=evaluation.rationale,
            )
            assert opened_case is not None
            assert opened_case.status.value == "waiting_for_evidence"
            await transaction.commit()

        async with unit_of_work as transaction:
            assert await transaction.match_evaluations.add_if_absent(evaluation) is False
            persisted_evaluation = await transaction.match_evaluations.find_by_fingerprint(
                evaluation.fingerprint
            )
            assert persisted_evaluation == evaluation
            same_case = await transaction.match_resolution_cases.synchronize(
                evaluation,
                occurred_at=NOW + timedelta(minutes=1),
                closure_rationale=evaluation.rationale,
            )
            assert same_case is not None
            assert same_case.case_id == opened_case.case_id
            assert same_case.revision == 1

            newer_policy_evaluation = OpportunityMatchEvaluation.create(
                candidate=candidate,
                status=OpportunityMatchEvaluationStatus.UNCERTAIN,
                suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
                basis=evaluation.basis,
                rationale="A policy refresh still needs independent identity evidence.",
                compared_source_item_count=2,
                evaluated_at=NOW + timedelta(minutes=2),
                evaluation_version="identity-evidence-v2",
            )
            assert newer_policy_evaluation.fingerprint != evaluation.fingerprint
            assert (
                await transaction.match_evaluations.add_if_absent(newer_policy_evaluation) is True
            )
            refreshed_case = await transaction.match_resolution_cases.synchronize(
                newer_policy_evaluation,
                occurred_at=NOW + timedelta(minutes=2, seconds=1),
                closure_rationale=newer_policy_evaluation.rationale,
            )
            assert refreshed_case is not None
            assert refreshed_case.case_id == opened_case.case_id
            assert refreshed_case.revision == 2
            await transaction.commit()

        async with unit_of_work as transaction:
            waiting_cases = await transaction.match_resolution_cases.list_waiting_for_evidence(
                limit=20
            )
            assert len(waiting_cases) == 1
            assert waiting_cases[0].case_id == opened_case.case_id
            assert waiting_cases[0].current_evaluation == newer_policy_evaluation

        decisive_evaluation = OpportunityMatchEvaluation.create(
            candidate=candidate,
            status=OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT,
            suggested_outcome=MatchOutcome.DISTINCT_OPPORTUNITY,
            basis=make_basis(MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS),
            rationale="New explicit official identifiers establish distinct occurrences.",
            compared_source_item_count=2,
            evaluated_at=NOW + timedelta(minutes=3),
            evaluation_version="identity-evidence-v3",
        )
        resolution_decision = make_decision(
            first,
            third,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
            at=NOW + timedelta(minutes=3),
        )
        async with unit_of_work as transaction:
            assert await transaction.match_evaluations.add_if_absent(decisive_evaluation) is True
            await transaction.match_decisions.add(resolution_decision)
            resolved_case = await transaction.match_resolution_cases.synchronize(
                decisive_evaluation,
                occurred_at=NOW + timedelta(minutes=3, seconds=1),
                closure_rationale=decisive_evaluation.rationale,
            )
            assert resolved_case is not None
            assert resolved_case.status.value == "resolved"
            assert resolved_case.revision == 3
            await transaction.commit()

        async with unit_of_work as transaction:
            assert (
                await transaction.match_resolution_cases.list_waiting_for_evidence(limit=20)
            ) == ()

        async with engine.connect() as connection:
            case_revisions = (
                await connection.execute(
                    text(
                        "SELECT revision, event_type, status "
                        "FROM opportunity_match_resolution_case_revisions "
                        "WHERE case_id = :case_id ORDER BY revision"
                    ),
                    {"case_id": opened_case.case_id},
                )
            ).all()
        assert case_revisions == [
            (1, "opened", "waiting_for_evidence"),
            (2, "evidence_refreshed", "waiting_for_evidence"),
            (3, "resolved", "resolved"),
        ]

        async with unit_of_work as transaction:
            active = await transaction.cannot_link_constraints.list_active_for_pair(
                second,
                first,
            )
            candidates = await transaction.match_candidates.list_for_source_item(
                source_item_id,
                1,
            )
            current = await transaction.cannot_link_constraints.get_current(
                first_constraint.constraint_id
            )
        assert active == (first_constraint,)
        assert candidates == (candidate,)
        assert current == first_constraint

        release_decision = make_decision(
            first,
            second,
            MatchOutcome.SAME_OPPORTUNITY,
            MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
            at=NOW + timedelta(hours=1),
        )
        released = CannotLinkConstraint.release(
            first_constraint,
            reevaluation=release_decision,
            rationale="A verified shared identifier resolves the earlier conflict.",
            at=NOW + timedelta(hours=1),
        )
        decision_ids.append(release_decision.decision_id)
        revision_ids.append(released.revision_id)

        async with unit_of_work as transaction:
            await transaction.match_decisions.add(release_decision)
            await transaction.cannot_link_constraints.add_revision(
                released,
                expected_previous_revision_id=first_constraint.revision_id,
            )
            await transaction.commit()

        async with unit_of_work as transaction:
            assert (
                await transaction.cannot_link_constraints.get_current(
                    first_constraint.constraint_id
                )
            ) == released
            assert (
                await transaction.cannot_link_constraints.list_active_for_pair(first, second)
            ) == ()

        # A released historical constraint no longer blocks a new active separation.
        second_distinct_decision = make_decision(
            first,
            second,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.EXPLICITLY_DISTINCT_DECLARATIONS,
            at=NOW + timedelta(hours=2),
        )
        second_constraint = CannotLinkConstraint.from_decision(
            second_distinct_decision,
            rationale="A later review establishes a distinct occurrence.",
        )
        decision_ids.append(second_distinct_decision.decision_id)
        constraint_ids.append(second_constraint.constraint_id)
        revision_ids.append(second_constraint.revision_id)

        async with unit_of_work as transaction:
            await transaction.match_decisions.add(second_distinct_decision)
            await transaction.cannot_link_constraints.add_initial(second_constraint)
            await transaction.commit()

        async with unit_of_work as transaction:
            active = await transaction.cannot_link_constraints.list_active_for_pair(first, second)
        assert active == (second_constraint,)

        duplicate_decision = make_decision(
            first,
            second,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            MatchCriterion.CONFLICTING_OCCURRENCE_IDENTIFIERS,
            at=NOW + timedelta(hours=3),
        )
        duplicate_constraint = CannotLinkConstraint.from_decision(
            duplicate_decision,
            rationale="This duplicate is expected to violate active-pair uniqueness.",
        )
        with pytest.raises(ActiveConstraintConflict):
            async with unit_of_work as transaction:
                await transaction.match_decisions.add(duplicate_decision)
                await transaction.cannot_link_constraints.add_initial(duplicate_constraint)
                await transaction.commit()

    finally:
        await _clean_dedicated_test_database(engine)
        await engine.dispose()


@pytest.mark.asyncio
async def test_postgres_pair_advisory_lock_serializes_conflicting_decisions() -> None:
    """A pair read is serialized even before a cannot-link row exists."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )
    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated database whose name ends in _test."
        )
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("PostgreSQL integration tests require the Psycopg 3 driver.")

    alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    serialized_url = url.render_as_string(hide_password=False)
    alembic_config.set_main_option("sqlalchemy.url", serialized_url.replace("%", "%%"))
    previous_migration_url = os.environ.get("EVENTLINK_DATABASE_URL")
    os.environ["EVENTLINK_DATABASE_URL"] = serialized_url
    try:
        await asyncio.to_thread(alembic_command.upgrade, alembic_config, "head")
    finally:
        if previous_migration_url is None:
            os.environ.pop("EVENTLINK_DATABASE_URL", None)
        else:
            os.environ["EVENTLINK_DATABASE_URL"] = previous_migration_url

    engine = create_postgres_async_engine(url)
    session_factory = create_async_session_factory(engine)
    first_id = new_entity_id()
    second_id = new_entity_id()
    distinct_decision = make_decision(
        first_id,
        second_id,
        MatchOutcome.DISTINCT_OPPORTUNITY,
        MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
    )
    distinct_constraint = CannotLinkConstraint.from_decision(
        distinct_decision,
        rationale="The first transaction records a conflicting trusted identifier.",
    )

    same_command = RecordOpportunityMatchDecisionCommand(
        opportunity_a_id=second_id,
        opportunity_b_id=first_id,
        outcome=MatchOutcome.SAME_OPPORTUNITY,
        basis=make_basis(MatchCriterion.SAME_CANONICAL_EVENT_URL),
        rationale="The competing transaction attempts a same-identity decision.",
        requested_by="postgres-concurrency-test",
        authority=DecisionAuthority.HUMAN_REVIEW,
        decided_at=NOW + timedelta(minutes=1),
    )
    await _seed_catalogue_rows(engine, opportunity_ids=(first_id, second_id))
    first_uow = SqlAlchemyMatchingUnitOfWork(session_factory)
    second_uow = SqlAlchemyMatchingUnitOfWork(session_factory)
    second_started = asyncio.Event()
    decision_use_case = RecordOpportunityMatchDecision(second_uow)
    try:
        async with first_uow as transaction:
            assert (
                await transaction.cannot_link_constraints.list_active_for_pair(
                    first_id,
                    second_id,
                )
                == ()
            )

            async def attempt_same_decision() -> None:
                second_started.set()
                await decision_use_case.execute(same_command)

            competing_task = asyncio.create_task(attempt_same_decision())
            await second_started.wait()
            # Let the second connection reach PostgreSQL while the first transaction
            # deliberately retains the pair advisory lock.
            await asyncio.sleep(0.1)
            await transaction.match_decisions.add(distinct_decision)
            await transaction.cannot_link_constraints.add_initial(distinct_constraint)
            await transaction.commit()

        with pytest.raises(InvariantViolation, match="active pair-specific"):
            await competing_task

        async with second_uow as transaction:
            active = await transaction.cannot_link_constraints.list_active_for_pair(
                first_id,
                second_id,
            )
        assert active == (distinct_constraint,)

        # Replaying the same proof for the unordered pair must reuse the existing
        # audit decision and its active constraint instead of appending duplicates.
        replay = await RecordOpportunityMatchDecision(
            SqlAlchemyMatchingUnitOfWork(session_factory)
        ).execute(
            RecordOpportunityMatchDecisionCommand(
                opportunity_a_id=second_id,
                opportunity_b_id=first_id,
                outcome=MatchOutcome.DISTINCT_OPPORTUNITY,
                basis=distinct_decision.basis,
                rationale="Retry after a worker redelivery.",
                requested_by="postgres-concurrency-test-retry",
                authority=DecisionAuthority.HUMAN_REVIEW,
                decided_at=NOW + timedelta(minutes=2),
            )
        )
        assert replay.already_recorded is True
        assert replay.decision == distinct_decision
        assert replay.cannot_link_constraint == distinct_constraint

        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            existing = await transaction.match_decisions.find_equivalent(
                first_id,
                second_id,
                MatchOutcome.DISTINCT_OPPORTUNITY,
                distinct_decision.basis,
            )
        assert existing == distinct_decision
    finally:
        await _clean_dedicated_test_database(engine)
        await engine.dispose()


@pytest.mark.asyncio
async def test_postgres_catalogue_repositories_preserve_source_and_opportunity_versions() -> None:
    """Persist two SourceItems and prove source membership is version-scoped."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )
    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated database whose name ends in _test."
        )
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("PostgreSQL integration tests require the Psycopg 3 driver.")

    alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    serialized_url = url.render_as_string(hide_password=False)
    alembic_config.set_main_option("sqlalchemy.url", serialized_url.replace("%", "%%"))
    previous_migration_url = os.environ.get("EVENTLINK_DATABASE_URL")
    os.environ["EVENTLINK_DATABASE_URL"] = serialized_url
    try:
        await asyncio.to_thread(alembic_command.upgrade, alembic_config, "head")
    finally:
        if previous_migration_url is None:
            os.environ.pop("EVENTLINK_DATABASE_URL", None)
        else:
            os.environ["EVENTLINK_DATABASE_URL"] = previous_migration_url

    engine = create_postgres_async_engine(url)
    unit_of_work = SqlAlchemyCatalogUnitOfWork(create_async_session_factory(engine))
    first_source = make_source_item(title="Original source publication", external_item_id="item-1")
    second_source = make_source_item(title="Another source publication", external_item_id="item-2")
    try:
        async with unit_of_work as transaction:
            await transaction.source_items.add_initial(first_source)
            await transaction.source_items.add_initial(second_source)
            await transaction.source_item_observations.add(
                SourceItemObservation.create(
                    source_item=first_source,
                    provenance=first_source.provenance,
                )
            )
            await transaction.commit()

        # Retrieving unchanged content creates another observation, not a new content version.
        repeated_provenance = SourceProvenance(
            source_id=first_source.identity.source_id,
            connector_id=first_source.provenance.connector_id,
            original_url=first_source.provenance.original_url,
            retrieved_at=NOW + timedelta(minutes=30),
            query_id=first_source.provenance.query_id,
            job_id=first_source.provenance.job_id,
        )
        async with unit_of_work as transaction:
            await transaction.source_item_observations.add(
                SourceItemObservation.create(
                    source_item=first_source,
                    provenance=repeated_provenance,
                )
            )
            await transaction.commit()

        first_revision = first_source.revise(
            identity=first_source.identity,
            provenance=SourceProvenance(
                source_id=first_source.identity.source_id,
                connector_id="catalogue-integration-test",
                original_url=first_source.provenance.original_url,
                retrieved_at=NOW + timedelta(hours=1),
            ),
            content_fingerprint="b" * 64,
            title="Updated source publication",
            snippet=first_source.snippet,
            normalized_text="Updated source content.",
            author_label=first_source.author_label,
            raw_content_ref=first_source.raw_content_ref,
            content_type=first_source.content_type,
            language=first_source.language,
            published_at=first_source.published_at,
            source_updated_at=first_source.source_updated_at,
            completeness=first_source.completeness,
        )
        async with unit_of_work as transaction:
            await transaction.source_items.add_revision(
                first_revision,
                expected_previous_version=1,
            )
            await transaction.source_item_observations.add(
                SourceItemObservation.create(
                    source_item=first_revision,
                    provenance=first_revision.provenance,
                )
            )
            await transaction.commit()

        async with unit_of_work as transaction:
            assert await transaction.source_items.get_version(first_source.source_item_id, 1) == (
                first_source
            )
            assert await transaction.source_items.get_current(first_source.source_item_id) == (
                first_revision
            )

        opportunity = CanonicalOpportunity.create(
            title="Versioned catalogue opportunity",
            category="scholarship",
            source_item_ids=frozenset({first_source.source_item_id}),
            at=NOW + timedelta(hours=2),
            organizer="Integration organizer",
            description="Source membership changes are stored per opportunity version.",
        )
        async with unit_of_work as transaction:
            await transaction.opportunities.add_initial(opportunity)
            await transaction.commit()

        opportunity_v2 = opportunity.attach_source_item(
            second_source.source_item_id,
            at=NOW + timedelta(hours=3),
        )
        async with unit_of_work as transaction:
            await transaction.opportunities.add_revision(
                opportunity_v2,
                expected_previous_version=1,
            )
            await transaction.commit()

        async with unit_of_work as transaction:
            historical = await transaction.opportunities.get_version(
                opportunity.opportunity_id,
                1,
            )
            current = await transaction.opportunities.get_current(opportunity.opportunity_id)
        assert historical == opportunity
        assert current == opportunity_v2
        assert current is not None
        assert current.source_item_ids == frozenset(
            {first_source.source_item_id, second_source.source_item_id}
        )

        async with engine.begin() as connection:
            result = await connection.execute(
                text(
                    "SELECT source_item_id, source_item_version "
                    "FROM canonical_opportunity_source_links "
                    "WHERE opportunity_id = :opportunity_id AND attached_in_version = 2 "
                    "ORDER BY source_item_id"
                ),
                {"opportunity_id": opportunity.opportunity_id},
            )
            versioned_links = result.all()
        assert versioned_links == [
            (first_source.source_item_id, 2),
            (second_source.source_item_id, 1),
        ]

        async with engine.begin() as connection:
            observation_rows = await connection.execute(
                text(
                    "SELECT source_item_version, retrieved_at "
                    "FROM source_item_observations "
                    "WHERE source_item_id = :source_item_id "
                    "ORDER BY retrieved_at"
                ),
                {"source_item_id": first_source.source_item_id},
            )
            observations = observation_rows.all()
        assert [row.source_item_version for row in observations] == [1, 1, 2]
        assert [row.retrieved_at for row in observations] == [
            NOW,
            NOW + timedelta(minutes=30),
            NOW + timedelta(hours=1),
        ]
    finally:
        await _clean_dedicated_test_database(engine)
        await engine.dispose()


@pytest.mark.asyncio
async def test_postgres_normalized_source_ingestion_is_idempotent_and_versioned() -> None:
    """Persist one identity once, observe unchanged content, and append a changed version."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )
    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated database whose name ends in _test."
        )
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("PostgreSQL integration tests require the Psycopg 3 driver.")

    alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    serialized_url = url.render_as_string(hide_password=False)
    alembic_config.set_main_option("sqlalchemy.url", serialized_url.replace("%", "%%"))
    previous_migration_url = os.environ.get("EVENTLINK_DATABASE_URL")
    os.environ["EVENTLINK_DATABASE_URL"] = serialized_url
    try:
        await asyncio.to_thread(alembic_command.upgrade, alembic_config, "head")
    finally:
        if previous_migration_url is None:
            os.environ.pop("EVENTLINK_DATABASE_URL", None)
        else:
            os.environ["EVENTLINK_DATABASE_URL"] = previous_migration_url

    engine = create_postgres_async_engine(url)
    unit_of_work = SqlAlchemyCatalogUnitOfWork(create_async_session_factory(engine))
    use_case = PersistNormalizedSourceItem(unit_of_work)
    source_id = new_entity_id()
    identity = SourceIdentity(
        source_id=source_id,
        external_item_id="application-ingestion-item-1",
        canonical_url="https://ingestion.integration.example/opportunities/1",
    )

    def candidate(*, fingerprint: str, at: datetime, title: str) -> SourceItem:
        provenance = SourceProvenance(
            source_id=source_id,
            connector_id="application-ingestion-integration-test",
            original_url="https://ingestion.integration.example/opportunities/1",
            retrieved_at=at,
        )
        return SourceItem.create(
            identity=identity,
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            normalized_text=f"Normalized contents: {title}",
            content_type="text/html",
        )

    authorization = SourceAuthorization(
        source_id=source_id,
        source_name="Approved ingestion integration source",
        governance_status=GovernanceStatus.APPROVED,
        approved_scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.PUBLIC_FEED,
                        operation=SourceOperation.STORE_CONTENT,
                        content_type="text/html",
                        purpose="opportunity_discovery",
                    )
                }
            )
        ),
        policy_reference="https://ingestion.integration.example/terms",
        policy_version="integration-policy-v1",
        reviewed_at=NOW - timedelta(days=1),
        review_due_at=NOW + timedelta(days=30),
    )
    authorization_revision = SourceAuthorizationRevision(
        authorization=authorization,
        version=1,
        recorded_at=NOW,
        decided_by="integration-ingestion-test-registrar",
        change_reason="Approved storage scope for normalized ingestion test.",
    )
    async with unit_of_work as transaction:
        await transaction.source_authorizations.add_initial(authorization_revision)
        await transaction.commit()

    def persist_command(item: SourceItem) -> PersistNormalizedSourceItemCommand:
        return PersistNormalizedSourceItemCommand(
            source_item=item,
            access_method=SourceAccessMethod.PUBLIC_FEED,
            purpose="opportunity_discovery",
        )

    try:
        created = await use_case.execute(
            persist_command(candidate(fingerprint="a" * 64, at=NOW, title="Initial title"))
        )
        unchanged = await use_case.execute(
            persist_command(
                candidate(
                    fingerprint="a" * 64,
                    at=NOW + timedelta(minutes=20),
                    title="Initial title",
                )
            )
        )
        revised = await use_case.execute(
            persist_command(
                candidate(
                    fingerprint="b" * 64,
                    at=NOW + timedelta(hours=1),
                    title="Revised title",
                )
            )
        )

        assert created.disposition is SourceItemPersistenceDisposition.CREATED
        assert unchanged.disposition is SourceItemPersistenceDisposition.UNCHANGED
        assert revised.disposition is SourceItemPersistenceDisposition.REVISED
        assert created.source_item.source_item_id == unchanged.source_item.source_item_id
        assert created.source_item.source_item_id == revised.source_item.source_item_id
        assert revised.source_item.version == 2

        async with engine.begin() as connection:
            counts = await connection.execute(
                text(
                    "SELECT "
                    "(SELECT count(*) FROM source_items WHERE source_id = :source_id), "
                    "(SELECT count(*) FROM source_item_versions WHERE source_item_id = :item_id), "
                    "(SELECT count(*) FROM source_item_observations "
                    "WHERE source_item_id = :item_id)"
                ),
                {
                    "source_id": source_id,
                    "item_id": created.source_item.source_item_id,
                },
            )
            source_count, version_count, observation_count = counts.one()
            version_rows = await connection.execute(
                text(
                    "SELECT source_item_version FROM source_item_observations "
                    "WHERE source_item_id = :item_id ORDER BY retrieved_at"
                ),
                {"item_id": created.source_item.source_item_id},
            )
            observed_versions = [row[0] for row in version_rows.all()]
        assert (source_count, version_count, observation_count) == (1, 2, 3)
        assert observed_versions == [1, 1, 2]
        async with engine.begin() as connection:
            registry_counts = await connection.execute(
                text(
                    "SELECT "
                    "(SELECT count(*) FROM source_authorizations WHERE source_id = :source_id), "
                    "(SELECT count(*) FROM source_authorization_versions "
                    "WHERE source_id = :source_id)"
                ),
                {"source_id": source_id},
            )
            assert registry_counts.one() == (1, 1)
    finally:
        await _clean_dedicated_test_database(engine)
        await engine.dispose()


@pytest.mark.asyncio
async def test_postgres_source_authorization_registry_preserves_history() -> None:
    """Run owner-authenticated registration, approval and suspension on real PostgreSQL."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )
    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated database whose name ends in _test."
        )
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("PostgreSQL integration tests require the Psycopg 3 driver.")

    alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    serialized_url = url.render_as_string(hide_password=False)
    alembic_config.set_main_option("sqlalchemy.url", serialized_url.replace("%", "%%"))
    previous_migration_url = os.environ.get("EVENTLINK_DATABASE_URL")
    os.environ["EVENTLINK_DATABASE_URL"] = serialized_url
    try:
        await asyncio.to_thread(alembic_command.upgrade, alembic_config, "head")
    finally:
        if previous_migration_url is None:
            os.environ.pop("EVENTLINK_DATABASE_URL", None)
        else:
            os.environ["EVENTLINK_DATABASE_URL"] = previous_migration_url

    engine = create_postgres_async_engine(url)
    unit_of_work = SqlAlchemyCatalogUnitOfWork(create_async_session_factory(engine))
    owner_actor = AuthenticatedActor(
        issuer="https://identity.integration.example",
        subject="eventlink-agent-project-owner",
        authenticated_at=NOW,
        authentication_method="integration-test-bearer",
    )
    owner_authorizer = ProjectOwnerSourceGovernanceAuthorizer(
        owner_issuer=owner_actor.issuer,
        owner_subject=owner_actor.subject,
    )
    service = ManageSourceGovernance(unit_of_work, owner_authorizer)
    scope = ApprovedScope(
        uses=frozenset(
            {
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_FEED,
                    operation=SourceOperation.DISCOVER,
                    content_type="application/rss+xml",
                    purpose="opportunity_discovery",
                ),
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_FEED,
                    operation=SourceOperation.STORE_CONTENT,
                    content_type="text/html",
                    purpose="opportunity_discovery",
                ),
            }
        )
    )

    try:
        registered = await service.register_source(
            RegisterSourceCommand(
                source_name="Official governance integration source",
                actor=owner_actor,
                change_reason="Source registered; access remains closed pending review.",
            )
        )
        initial = registered.revision
        registration = initial.authorization
        assert initial.version == 1
        assert registration.governance_status is GovernanceStatus.REVIEW_REQUIRED

        async with unit_of_work as transaction:
            current_before_approval = await transaction.source_authorizations.get_current(
                registration.source_id,
                for_update=True,
            )
            assert current_before_approval == initial

        approved_result = await service.approve_source(
            ApproveSourceCommand(
                source_id=registration.source_id,
                actor=owner_actor,
                approved_scope=scope,
                policy_reference="https://governance.integration.example/terms",
                policy_version="policy-v1",
                review_due_at=NOW + timedelta(days=90),
                change_reason="Terms reviewed; exact discovery and storage permissions approved.",
            )
        )
        approval = approved_result.revision
        assert approval.version == 2
        assert approval.authorization.governance_status is GovernanceStatus.APPROVED
        health_service = RecordSourceOperationalStatus(unit_of_work)
        healthy_state = await health_service.execute(
            RecordSourceOperationalStatusCommand(
                source_id=registration.source_id,
                operational_status=OperationalStatus.ENABLED,
                observed_by="integration-health-monitor",
                change_reason="The official feed returned a successful health response.",
            )
        )
        assert healthy_state.state.version == 1

        fetch_decision = await EvaluateSourceUsage(unit_of_work).execute(
            EvaluateSourceUsageCommand(
                source_id=registration.source_id,
                access_method=SourceAccessMethod.PUBLIC_FEED,
                operation=SourceOperation.DISCOVER,
                content_type="application/rss+xml",
                purpose="opportunity_discovery",
            )
        )
        assert fetch_decision.decision.allowed

        unavailable_state = await health_service.execute(
            RecordSourceOperationalStatusCommand(
                source_id=registration.source_id,
                operational_status=OperationalStatus.UNAVAILABLE,
                observed_by="integration-health-monitor",
                change_reason="The feed health check timed out.",
            )
        )
        assert unavailable_state.state.version == 2
        unavailable_decision = await EvaluateSourceUsage(unit_of_work).execute(
            EvaluateSourceUsageCommand(
                source_id=registration.source_id,
                access_method=SourceAccessMethod.PUBLIC_FEED,
                operation=SourceOperation.DISCOVER,
                content_type="application/rss+xml",
                purpose="opportunity_discovery",
            )
        )
        assert unavailable_decision.decision.denial_reason.value == "SOURCE_NOT_OPERATIONAL"

        healthy_again = await health_service.execute(
            RecordSourceOperationalStatusCommand(
                source_id=registration.source_id,
                operational_status=OperationalStatus.ENABLED,
                observed_by="integration-health-monitor",
                change_reason="The official feed recovered and passed its health check.",
            )
        )
        assert healthy_again.state.version == 3

        async with unit_of_work as transaction:
            first = await transaction.source_authorizations.get_version(registration.source_id, 1)
            second = await transaction.source_authorizations.get_version(registration.source_id, 2)
            assert first == initial
            assert second == approval

        suspended_result = await service.suspend_source(
            SuspendSourceCommand(
                source_id=registration.source_id,
                actor=owner_actor,
                change_reason="Suspended pending an updated source policy review.",
            )
        )
        suspended = suspended_result.revision
        assert suspended.version == 3
        assert suspended.authorization.governance_status is GovernanceStatus.SUSPENDED
        current = await EvaluateSourceUsage(unit_of_work).execute(
            EvaluateSourceUsageCommand(
                source_id=registration.source_id,
                access_method=SourceAccessMethod.PUBLIC_FEED,
                operation=SourceOperation.DISCOVER,
                content_type="application/rss+xml",
                purpose="opportunity_discovery",
            )
        )
        assert current.decision.denial_reason.value == "GOVERNANCE_NOT_APPROVED"

        async with unit_of_work as transaction:
            current_revision = await transaction.source_authorizations.get_current(
                registration.source_id
            )
            current_operational_state = await transaction.source_operational_states.get_current(
                registration.source_id
            )
            assert current_revision == suspended
            assert current_operational_state == healthy_again.state
            with pytest.raises(PersistenceConcurrencyConflict):
                await transaction.source_authorizations.add_revision(
                    suspended,
                    expected_previous_version=1,
                )

        async with engine.begin() as connection:
            counts = await connection.execute(
                text(
                    "SELECT count(*), count(DISTINCT governance_status) "
                    "FROM source_authorization_versions WHERE source_id = :source_id"
                ),
                {"source_id": registration.source_id},
            )
            assert counts.one() == (3, 3)
    finally:
        await _clean_dedicated_test_database(engine)
        await engine.dispose()


@pytest.mark.asyncio
async def test_postgres_rss_connector_checks_health_discovers_and_persists_publications() -> None:
    """Exercise real governance/catalogue persistence with an offline RSS transport."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )
    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated database whose name ends in _test."
        )
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("PostgreSQL integration tests require the Psycopg 3 driver.")

    alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    serialized_url = url.render_as_string(hide_password=False)
    alembic_config.set_main_option("sqlalchemy.url", serialized_url.replace("%", "%%"))
    previous_migration_url = os.environ.get("EVENTLINK_DATABASE_URL")
    os.environ["EVENTLINK_DATABASE_URL"] = serialized_url
    try:
        await asyncio.to_thread(alembic_command.upgrade, alembic_config, "head")
    finally:
        if previous_migration_url is None:
            os.environ.pop("EVENTLINK_DATABASE_URL", None)
        else:
            os.environ["EVENTLINK_DATABASE_URL"] = previous_migration_url

    engine = create_postgres_async_engine(url)
    unit_of_work = SqlAlchemyCatalogUnitOfWork(create_async_session_factory(engine))
    owner_actor = AuthenticatedActor(
        issuer="https://identity.integration.example",
        subject="eventlink-agent-project-owner",
        authenticated_at=datetime.now(UTC),
        authentication_method="integration-test-bearer",
    )
    service = ManageSourceGovernance(
        unit_of_work,
        ProjectOwnerSourceGovernanceAuthorizer(
            owner_issuer=owner_actor.issuer,
            owner_subject=owner_actor.subject,
        ),
    )
    source_name = "RSS connector PostgreSQL integration source"
    feed_url = "https://rss.integration.example/opportunities.xml"
    feed_document = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Integration feed</title>
<item><guid>postgres-grant-001</guid><title>PostgreSQL integration grant</title>
<link>https://rss.integration.example/grants/001</link>
<description>Funding for an integration test.</description>
<author>Integration Publisher</author>
<pubDate>Tue, 15 Dec 2026 12:00:00 GMT</pubDate></item>
</channel></rss>"""
    requested_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        return httpx.Response(
            200,
            headers={"content-type": "application/rss+xml; charset=utf-8"},
            content=feed_document,
        )

    http_client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        trust_env=False,
    )
    connector = None
    try:
        registered = await service.register_source(
            RegisterSourceCommand(
                source_name=source_name,
                actor=owner_actor,
                change_reason="Register a dedicated source for connector integration testing.",
            )
        )
        source_id = registered.revision.authorization.source_id

        scope = ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.PUBLIC_FEED,
                        operation=SourceOperation.CHECK_HEALTH,
                        content_type="application/rss+xml",
                        purpose="source_health_monitoring",
                    ),
                    ApprovedUse(
                        access_method=SourceAccessMethod.PUBLIC_FEED,
                        operation=SourceOperation.DISCOVER,
                        content_type="application/rss+xml",
                        purpose="opportunity_discovery",
                    ),
                    ApprovedUse(
                        access_method=SourceAccessMethod.PUBLIC_FEED,
                        operation=SourceOperation.STORE_CONTENT,
                        content_type="application/rss+xml",
                        purpose="opportunity_discovery",
                    ),
                }
            )
        )
        approved = await service.approve_source(
            ApproveSourceCommand(
                source_id=source_id,
                actor=owner_actor,
                approved_scope=scope,
                policy_reference="https://governance.integration.example/rss-policy",
                policy_version="rss-policy-v1",
                review_due_at=datetime.now(UTC) + timedelta(days=60),
                change_reason="Approve only health, discovery and storage of this RSS feed.",
            )
        )
        assert approved.revision.authorization.governance_status is GovernanceStatus.APPROVED
        assert approved.revision.version == 2

        # The database has no operational status yet. CHECK_HEALTH must still be
        # authorized by its own exact scope before the mock HTTP GET is executed.
        async with unit_of_work as transaction:
            assert await transaction.source_operational_states.get_current(source_id) is None

        connector = RssFeedConnector(
            source_id=source_id,
            feed_url=feed_url,
            http_client=http_client,
        )
        evaluator = EvaluateSourceUsage(unit_of_work)
        operational_recorder = RecordSourceOperationalStatus(unit_of_work)
        connector_registry = StaticSourceConnectorRegistry((connector,))
        health = await CheckSourceConnectorHealth(
            connector_registry,
            evaluator,
            operational_recorder,
        ).execute(CheckSourceConnectorHealthCommand(source_id))
        assert health.health.content_type == "application/rss+xml"
        assert requested_urls == [feed_url]

        async with unit_of_work as transaction:
            healthy_state = await transaction.source_operational_states.get_current(source_id)
        assert healthy_state is not None
        assert healthy_state.status is OperationalStatus.ENABLED
        assert healthy_state.version == 1

        discovery = await DiscoverSourceItems(
            connector_registry,
            evaluator,
            operational_recorder,
            PersistNormalizedSourceItem(unit_of_work),
        ).execute(
            DiscoverSourceItemsCommand(
                source_id=source_id,
                purpose="opportunity_discovery",
                query_id=new_entity_id(),
                job_id=new_entity_id(),
                limit=5,
            )
        )
        assert requested_urls == [feed_url, feed_url]
        assert len(discovery.discovery.items) == 1
        assert discovery.discovery.items[0].identity.external_item_id == "postgres-grant-001"
        assert len(discovery.persisted_items) == 1
        assert discovery.persisted_items[0].disposition is SourceItemPersistenceDisposition.CREATED

        async with unit_of_work as transaction:
            final_state = await transaction.source_operational_states.get_current(source_id)
        assert final_state is not None
        assert final_state.status is OperationalStatus.ENABLED
        assert final_state.version == 2

        async with engine.connect() as connection:
            source_count = await connection.execute(
                text("SELECT count(*) FROM source_items WHERE source_id = :source_id"),
                {"source_id": source_id},
            )
            assert source_count.scalar_one() == 1
            observation_count = await connection.execute(
                text(
                    "SELECT count(*) FROM source_item_observations "
                    "WHERE source_item_id IN "
                    "(SELECT source_item_id FROM source_items WHERE source_id = :source_id)"
                ),
                {"source_id": source_id},
            )
            assert observation_count.scalar_one() == 1
    finally:
        if connector is not None:
            await connector.aclose()
        await http_client.aclose()
        await _clean_dedicated_test_database(engine)
        await engine.dispose()


@pytest.mark.asyncio
async def test_postgres_source_acquisition_budget_serializes_different_cases() -> None:
    """Concurrent cases cannot reserve the same final rolling source-budget slot."""
    from opportunity_agent.domain.matching.policies.match_resolution_acquisition_budget import (
        MatchResolutionAcquisitionBudget,
    )

    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )
    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated database whose name ends in _test."
        )
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("PostgreSQL integration tests require the Psycopg 3 driver.")

    alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    serialized_url = url.render_as_string(hide_password=False)
    alembic_config.set_main_option("sqlalchemy.url", serialized_url.replace("%", "%%"))
    previous_migration_url = os.environ.get("EVENTLINK_DATABASE_URL")
    os.environ["EVENTLINK_DATABASE_URL"] = serialized_url
    try:
        await asyncio.to_thread(alembic_command.upgrade, alembic_config, "head")
    finally:
        if previous_migration_url is None:
            os.environ.pop("EVENTLINK_DATABASE_URL", None)
        else:
            os.environ["EVENTLINK_DATABASE_URL"] = previous_migration_url

    engine = create_postgres_async_engine(url)
    session_factory = create_async_session_factory(engine)
    source_id = new_entity_id()
    opportunity_ids = (new_entity_id(), new_entity_id())
    source_item_ids = (new_entity_id(), new_entity_id())
    case_evaluations = []
    try:
        for opportunity_id, source_item_id in zip(opportunity_ids, source_item_ids, strict=True):
            await _seed_catalogue_rows(
                engine,
                opportunity_ids=(opportunity_id,),
                source_item_id=source_item_id,
            )

            candidate = MatchCandidate(
                source_item_id=source_item_id,
                source_item_version=1,
                opportunity_id=opportunity_id,
                opportunity_version=OpportunityVersion(1),
                retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
                retrieval_version="acquisition-budget-integration-v1",
                retrieved_at=NOW,
            )
            case_evaluations.append(
                OpportunityMatchEvaluation.create(
                    candidate=candidate,
                    status=OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
                    suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
                    basis=make_basis(MatchCriterion.UNRESOLVED_IDENTITY),
                    rationale="Independent source evidence is required to resolve this identity.",
                    compared_source_item_count=2,
                    evaluated_at=NOW,
                )
            )

        cases = []
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            for index, evaluation in enumerate(case_evaluations):
                await transaction.match_candidates.add(evaluation.candidate)
                assert await transaction.match_evaluations.add_if_absent(evaluation) is True
                case = await transaction.match_resolution_cases.synchronize(
                    evaluation,
                    occurred_at=NOW + timedelta(seconds=index + 1),
                    closure_rationale=evaluation.rationale,
                )
                assert case is not None
                assert case.status.value == "waiting_for_evidence"
                cases.append(case)
            await transaction.commit()

        budget = MatchResolutionAcquisitionBudget(max_attempts_per_source_per_window=1)
        first_case, second_case = cases
        first_transaction = SqlAlchemyMatchingUnitOfWork(session_factory)
        second_started = asyncio.Event()

        async def reserve_second_case():
            async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
                second_started.set()
                result = await transaction.match_resolution_acquisition_attempts.reserve_attempt(
                    case_id=second_case.case_id,
                    case_revision=second_case.revision,
                    source_id=source_id,
                    connector_id="grants-gov-api-v1",
                    keyword_fingerprint="b" * 64,
                    at=NOW + timedelta(minutes=1),
                    budget=budget,
                )
                await transaction.commit()
                return result

        async with first_transaction as transaction:
            first_attempt = await transaction.match_resolution_acquisition_attempts.reserve_attempt(
                case_id=first_case.case_id,
                case_revision=first_case.revision,
                source_id=source_id,
                connector_id="grants-gov-api-v1",
                keyword_fingerprint="a" * 64,
                at=NOW + timedelta(minutes=1),
                budget=budget,
            )
            assert first_attempt is not None
            assert first_attempt.attempt_number == 1

            competing_reservation = asyncio.create_task(reserve_second_case())
            await asyncio.wait_for(second_started.wait(), timeout=5)
            # The second transaction reaches the shared source advisory lock while
            # the first transaction still owns the final rolling-budget slot.
            await asyncio.sleep(0.1)
            assert not competing_reservation.done()
            await transaction.commit()

        second_attempt = await asyncio.wait_for(competing_reservation, timeout=5)
        assert second_attempt is None

        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            first_history = await transaction.match_resolution_acquisition_attempts.list_for_case(
                first_case.case_id
            )
            second_history = await transaction.match_resolution_acquisition_attempts.list_for_case(
                second_case.case_id
            )
        assert len(first_history) == 1
        assert first_history[0].source_id == source_id
        assert second_history == ()
    finally:
        await _clean_dedicated_test_database(engine)
        await engine.dispose()


@pytest.mark.asyncio
async def test_postgres_acquisition_queue_skips_cases_locked_by_another_worker() -> None:
    """Two workers claim different waiting cases while the first keeps its row lock."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )
    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated database whose name ends in _test."
        )
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("PostgreSQL integration tests require the Psycopg 3 driver.")

    alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    serialized_url = url.render_as_string(hide_password=False)
    alembic_config.set_main_option("sqlalchemy.url", serialized_url.replace("%", "%%"))
    previous_migration_url = os.environ.get("EVENTLINK_DATABASE_URL")
    os.environ["EVENTLINK_DATABASE_URL"] = serialized_url
    try:
        await asyncio.to_thread(alembic_command.upgrade, alembic_config, "head")
    finally:
        if previous_migration_url is None:
            os.environ.pop("EVENTLINK_DATABASE_URL", None)
        else:
            os.environ["EVENTLINK_DATABASE_URL"] = previous_migration_url

    engine = create_postgres_async_engine(url)
    session_factory = create_async_session_factory(engine)
    opportunities = (new_entity_id(), new_entity_id())
    source_items = (new_entity_id(), new_entity_id())
    evaluations = []
    try:
        for opportunity_id, source_item_id in zip(opportunities, source_items, strict=True):
            await _seed_catalogue_rows(
                engine,
                opportunity_ids=(opportunity_id,),
                source_item_id=source_item_id,
            )
            candidate = MatchCandidate(
                source_item_id=source_item_id,
                source_item_version=1,
                opportunity_id=opportunity_id,
                opportunity_version=OpportunityVersion(1),
                retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
                retrieval_version="acquisition-queue-integration-v1",
                retrieved_at=NOW,
            )
            evaluations.append(
                OpportunityMatchEvaluation.create(
                    candidate=candidate,
                    status=OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
                    suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
                    basis=make_basis(MatchCriterion.UNRESOLVED_IDENTITY),
                    rationale="The source evidence does not yet resolve this identity.",
                    compared_source_item_count=2,
                    evaluated_at=NOW,
                )
            )

        expected_case_ids = []
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            for index, evaluation in enumerate(evaluations):
                await transaction.match_candidates.add(evaluation.candidate)
                assert await transaction.match_evaluations.add_if_absent(evaluation) is True
                case = await transaction.match_resolution_cases.synchronize(
                    evaluation,
                    occurred_at=NOW + timedelta(seconds=index + 1),
                    closure_rationale=evaluation.rationale,
                )
                assert case is not None
                assert case.status.value == "waiting_for_evidence"
                expected_case_ids.append(case.case_id)
            await transaction.commit()

        first_worker = SqlAlchemyMatchingUnitOfWork(session_factory)
        second_started = asyncio.Event()
        async with first_worker as first_transaction:
            first_claim = await first_transaction.match_resolution_cases.list_waiting_for_evidence(
                limit=1
            )
            assert len(first_claim) == 1
            assert first_claim[0].case_id == expected_case_ids[0]

            async def claim_for_second_worker():
                async with SqlAlchemyMatchingUnitOfWork(session_factory) as second_transaction:
                    second_started.set()
                    claims = (
                        await second_transaction.match_resolution_cases.list_waiting_for_evidence(
                            limit=1
                        )
                    )
                    await second_transaction.commit()
                    return claims

            competing_claim = asyncio.create_task(claim_for_second_worker())
            await asyncio.wait_for(second_started.wait(), timeout=5)
            second_claim = await asyncio.wait_for(competing_claim, timeout=5)
            assert len(second_claim) == 1
            assert second_claim[0].case_id == expected_case_ids[1]
            assert second_claim[0].case_id != first_claim[0].case_id
            await first_transaction.commit()

        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            remaining = await transaction.match_resolution_cases.list_waiting_for_evidence(limit=10)
        assert {case.case_id for case in remaining} == set(expected_case_ids)
    finally:
        await _clean_dedicated_test_database(engine)
        await engine.dispose()
