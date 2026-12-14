"""Real PostgreSQL lifecycle coverage, opt-in through a dedicated test database URL."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command as alembic_command
from alembic.config import Config
from sqlalchemy import delete
from sqlalchemy.engine import make_url

from opportunity_agent.application.contracts.commands.record_opportunity_match_decision import (
    RecordOpportunityMatchDecisionCommand,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    RecordOpportunityMatchDecision,
)
from opportunity_agent.domain.matching.entities.cannot_link_constraint import (
    CannotLinkConstraint,
)
from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.errors import ActiveConstraintConflict
from opportunity_agent.persistence.models import (
    CannotLinkConstraintModel,
    CannotLinkConstraintRevisionModel,
    MatchCandidateModel,
    OpportunityMatchDecisionModel,
)
from opportunity_agent.persistence.transactions import SqlAlchemyMatchingUnitOfWork

NOW = datetime(2026, 12, 14, 17, 0, tzinfo=UTC)
BACKEND_ROOT = Path(__file__).resolve().parents[3]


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
        source_item_version=7,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(3),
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

    decision_ids: list[EntityId] = [first_decision.decision_id]
    constraint_ids: list[EntityId] = [first_constraint.constraint_id]
    revision_ids: list[EntityId] = [first_constraint.revision_id]
    try:
        async with unit_of_work as transaction:
            await transaction.match_decisions.add(first_decision)
            await transaction.cannot_link_constraints.add_initial(first_constraint)
            await transaction.match_candidates.add(candidate)
            await transaction.commit()

        async with unit_of_work as transaction:
            active = await transaction.cannot_link_constraints.list_active_for_pair(
                second,
                first,
            )
            candidates = await transaction.match_candidates.list_for_source_item(
                source_item_id,
                7,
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
        async with engine.begin() as connection:
            if constraint_ids:
                # Delete successor revisions before predecessors to satisfy the
                # self-referential RESTRICT FK, then delete their aggregate pointers.
                for revision_id in reversed(revision_ids):
                    await connection.execute(
                        delete(CannotLinkConstraintRevisionModel).where(
                            CannotLinkConstraintRevisionModel.revision_id == revision_id
                        )
                    )
                await connection.execute(
                    delete(CannotLinkConstraintModel).where(
                        CannotLinkConstraintModel.constraint_id.in_(constraint_ids)
                    )
                )
            if decision_ids:
                await connection.execute(
                    delete(OpportunityMatchDecisionModel).where(
                        OpportunityMatchDecisionModel.decision_id.in_(
                            [identifier for identifier in decision_ids]
                        )
                    )
                )
            await connection.execute(
                delete(MatchCandidateModel).where(
                    MatchCandidateModel.source_item_id == source_item_id
                )
            )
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
    finally:
        async with engine.begin() as connection:
            await connection.execute(
                delete(CannotLinkConstraintRevisionModel).where(
                    CannotLinkConstraintRevisionModel.revision_id == distinct_constraint.revision_id
                )
            )
            await connection.execute(
                delete(CannotLinkConstraintModel).where(
                    CannotLinkConstraintModel.constraint_id == distinct_constraint.constraint_id
                )
            )
            await connection.execute(
                delete(OpportunityMatchDecisionModel).where(
                    OpportunityMatchDecisionModel.decision_id == distinct_decision.decision_id
                )
            )
        await engine.dispose()
