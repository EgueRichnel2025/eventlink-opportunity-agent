"""Real PostgreSQL coverage for version-linked opportunity page observations and reviews."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command as alembic_command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageReviewDecision,
    OpportunityPageVerification,
    PageInspectionStatus,
    PageReviewDecisionType,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
)
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.repositories.opportunity_page_verifications import (
    SqlAlchemyOpportunityPageVerificationRepository,
)
from opportunity_agent.persistence.repositories.source_authorizations import (
    SqlAlchemySourceAuthorizationRepository,
)

BACKEND_ROOT = Path(__file__).resolve().parents[3]


async def _clean_dedicated_test_database(engine: AsyncEngine) -> None:
    """Clear this integration suite's catalogue graph in the dedicated *_test DB."""
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE TABLE source_items, canonical_opportunities, "
                "source_authorizations CASCADE"
            )
        )


@pytest.mark.asyncio
async def test_postgres_page_observation_and_human_decision_are_version_linked_and_append_only():
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )

    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated PostgreSQL database whose name "
            "ends in _test."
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
    opportunity_id = new_entity_id()
    operator_source_id = new_entity_id()
    review_required_source_id = new_entity_id()
    page_source_item_id = new_entity_id()
    now = datetime.now(UTC)
    page_url = "https://funder.example.test/calls/summer-research"
    try:
        await _clean_dedicated_test_database(engine)
        async with engine.begin() as connection:
            # The verification points to exact immutable parent versions. Seed those
            # versioned aggregates in one transaction so deferred current-version FKs hold.
            await connection.execute(
                text(
                    "INSERT INTO canonical_opportunities "
                    "(opportunity_id, current_version, current_status, created_at) "
                    "VALUES (:id, 1, 'CANDIDATE', :now)"
                ),
                {"id": opportunity_id, "now": now},
            )
            await connection.execute(
                text(
                    "INSERT INTO canonical_opportunity_versions "
                    "(opportunity_id, version, status, title, category, updated_at) "
                    "VALUES (:id, 1, 'CANDIDATE', 'Summer research fellowship', 'RESEARCH', :now)"
                ),
                {"id": opportunity_id, "now": now},
            )
            await connection.execute(
                text(
                    "INSERT INTO source_authorizations "
                    "(source_id, current_version, current_status, created_at) "
                    "VALUES (:id, 1, 'APPROVED', :now)"
                ),
                {"id": operator_source_id, "now": now},
            )
            await connection.execute(
                text(
                    "INSERT INTO source_authorization_versions "
                    "(source_id, version, governance_status, source_name, approved_scope, "
                    "approved_hosts, policy_reference, policy_version, reviewed_at, "
                    "review_due_at, recorded_at, decided_by, change_reason) "
                    "VALUES (:id, 1, 'APPROVED', 'Page review integration operator', "
                    "CAST(:scope AS jsonb), CAST(:hosts AS jsonb), :policy_reference, "
                    ":policy_version, :now, :review_due_at, :now, 'integration-test', "
                    "'Seed exact approved page host for verification repository lookup')"
                ),
                {
                    "id": operator_source_id,
                    "scope": json.dumps(
                        [
                            {
                                "access_method": "PUBLIC_WEB_PAGE",
                                "operation": "FETCH_DETAILS",
                                "content_type": "text/html",
                                "purpose": "opportunity_verification",
                            },
                            {
                                "access_method": "PUBLIC_WEB_PAGE",
                                "operation": "STORE_CONTENT",
                                "content_type": "text/html",
                                "purpose": "opportunity_verification",
                            },
                        ]
                    ),
                    "hosts": json.dumps(["funder.example.test"]),
                    "policy_reference": "https://funder.example.test/terms",
                    "policy_version": "integration-v1",
                    "now": now,
                    "review_due_at": now + timedelta(days=45),
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO source_authorizations "
                    "(source_id, current_version, current_status, created_at) "
                    "VALUES (:id, 1, 'REVIEW_REQUIRED', :now)"
                ),
                {"id": review_required_source_id, "now": now},
            )
            await connection.execute(
                text(
                    "INSERT INTO source_authorization_versions "
                    "(source_id, version, governance_status, source_name, approved_scope, "
                    "approved_hosts, recorded_at, decided_by, change_reason) "
                    "VALUES (:id, 1, 'REVIEW_REQUIRED', 'Pending feed review', NULL, "
                    "CAST('[]' AS jsonb), :now, 'integration-test', "
                    "'Pending source requires documented policy review')"
                ),
                {"id": review_required_source_id, "now": now},
            )
            await connection.execute(
                text(
                    "INSERT INTO source_operational_states "
                    "(source_id, status, version, observed_at, observed_by, change_reason) "
                    "VALUES (:id, 'DEGRADED', 1, :now, 'integration-test', "
                    "'Seed connector health separately from policy approval')"
                ),
                {"id": operator_source_id, "now": now},
            )
            await connection.execute(
                text(
                    "INSERT INTO source_items "
                    "(source_item_id, source_id, canonical_url, current_version, created_at) "
                    "VALUES (:id, :source_id, :url, 1, :now)"
                ),
                {
                    "id": page_source_item_id,
                    "source_id": operator_source_id,
                    "url": page_url,
                    "now": now,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO source_item_versions "
                    "(source_item_id, version, connector_id, original_url, retrieved_at, "
                    "content_fingerprint, title, normalized_text, content_type, completeness) "
                    "VALUES (:id, 1, 'official_opportunity_page_fetcher', :url, :now, "
                    ":fingerprint, 'Summer research fellowship', 'Applications are open.', "
                    "'text/html', "
                    "CAST('{}' AS jsonb))"
                ),
                {
                    "id": page_source_item_id,
                    "url": page_url,
                    "now": now,
                    "fingerprint": "c" * 64,
                },
            )

        async with session_factory() as session, session.begin():
            authorization_repository = SqlAlchemySourceAuthorizationRepository(session)
            exact_matches = await authorization_repository.find_current_approved_by_host(
                "FUNDER.EXAMPLE.TEST."
            )
            subdomain_matches = await authorization_repository.find_current_approved_by_host(
                "apply.funder.example.test"
            )
            all_page_one, all_count = await authorization_repository.list_current_page(
                status=None,
                limit=1,
                offset=0,
            )
            all_page_two, all_count_second = await authorization_repository.list_current_page(
                status=None,
                limit=1,
                offset=1,
            )
            approved_page, approved_count = await authorization_repository.list_current_page(
                status=GovernanceStatus.APPROVED,
                limit=10,
                offset=0,
            )
            pending_page, pending_count = await authorization_repository.list_current_page(
                status=GovernanceStatus.REVIEW_REQUIRED,
                limit=10,
                offset=0,
            )
            degraded_page, degraded_count = await authorization_repository.list_current_page(
                status=GovernanceStatus.APPROVED,
                limit=10,
                offset=0,
                operational_status=OperationalStatus.DEGRADED,
                operational_observed_before=now + timedelta(seconds=1),
            )
            (
                stale_degraded_page,
                stale_degraded_count,
            ) = await authorization_repository.list_current_page(
                status=GovernanceStatus.APPROVED,
                limit=10,
                offset=0,
                operational_status=OperationalStatus.DEGRADED,
                operational_observed_before=now - timedelta(seconds=1),
            )
            (
                pending_degraded_page,
                pending_degraded_count,
            ) = await authorization_repository.list_current_page(
                status=GovernanceStatus.REVIEW_REQUIRED,
                limit=10,
                offset=0,
                operational_status=OperationalStatus.DEGRADED,
            )
            (
                searched_due_page,
                searched_due_count,
            ) = await authorization_repository.list_current_page(
                status=GovernanceStatus.APPROVED,
                limit=10,
                offset=0,
                search="PAGE REVIEW INTEGRATION",
                review_due_before=now + timedelta(days=60),
            )
            past_cutoff_page, past_cutoff_count = await authorization_repository.list_current_page(
                status=GovernanceStatus.APPROVED,
                limit=10,
                offset=0,
                search="page review integration",
                review_due_before=now + timedelta(days=30),
            )
        assert all_count == all_count_second == 2
        assert len(all_page_one) == len(all_page_two) == 1
        assert all_page_one[0].authorization.source_id != all_page_two[0].authorization.source_id
        assert approved_count == 1
        assert len(approved_page) == 1
        assert approved_page[0].authorization.source_id == operator_source_id
        assert pending_count == 1
        assert len(pending_page) == 1
        assert pending_page[0].authorization.source_id == review_required_source_id
        assert degraded_count == 1
        assert len(degraded_page) == 1
        assert degraded_page[0].authorization.source_id == operator_source_id
        assert stale_degraded_count == 0
        assert stale_degraded_page == ()
        assert pending_degraded_count == 0
        assert pending_degraded_page == ()
        assert searched_due_count == 1
        assert len(searched_due_page) == 1
        assert searched_due_page[0].authorization.source_id == operator_source_id
        assert past_cutoff_count == 0
        assert past_cutoff_page == ()

        # Advance the pending source to a new decision while retaining version one.
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE source_authorizations "
                    "SET current_version = 2, current_status = 'SUSPENDED' "
                    "WHERE source_id = :id"
                ),
                {"id": review_required_source_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO source_authorization_versions "
                    "(source_id, version, governance_status, source_name, approved_scope, "
                    "approved_hosts, policy_reference, policy_version, reviewed_at, "
                    "review_due_at, recorded_at, decided_by, change_reason) "
                    "VALUES (:id, 2, 'SUSPENDED', 'Pending feed review', NULL, "
                    "CAST('[]' AS jsonb), NULL, NULL, NULL, NULL, :now, "
                    "'integration-test', 'Suspend source while policy review is pending')"
                ),
                {"id": review_required_source_id, "now": now + timedelta(seconds=1)},
            )
        async with session_factory() as session, session.begin():
            history, history_count = await SqlAlchemySourceAuthorizationRepository(
                session
            ).list_versions(
                review_required_source_id,
                limit=10,
                offset=0,
            )
        assert history_count == 2
        assert tuple(item.version for item in history) == (2, 1)
        assert tuple(item.authorization.governance_status for item in history) == (
            GovernanceStatus.SUSPENDED,
            GovernanceStatus.REVIEW_REQUIRED,
        )
        assert history[0].change_reason == ("Suspend source while policy review is pending")

        assert len(exact_matches) == 1
        assert exact_matches[0].authorization.source_id == operator_source_id
        assert exact_matches[0].authorization.approved_hosts == frozenset({"funder.example.test"})
        assert subdomain_matches == ()

        async with engine.connect() as connection:
            index_definition = await connection.scalar(
                text(
                    "SELECT indexdef FROM pg_indexes "
                    "WHERE schemaname = 'public' "
                    "AND indexname = 'ix_source_authorization_versions_approved_hosts_gin'"
                )
            )
        assert index_definition is not None
        assert "USING gin" in index_definition
        assert "jsonb_path_ops" in index_definition

        verification = OpportunityPageVerification.create(
            opportunity_id=opportunity_id,
            opportunity_version=1,
            requested_url=page_url,
            destination_host="funder.example.test",
            operator_source_id=operator_source_id,
            page_source_item_id=page_source_item_id,
            page_source_item_version=1,
            status=PageInspectionStatus.UNCONFIRMED,
            status_reason="FETCH_SUCCEEDED_REQUIRES_HUMAN_REVIEW",
            observed_at=now,
        )
        review = OpportunityPageReviewDecision.create(
            verification_id=verification.verification_id,
            decision=PageReviewDecisionType.CONFIRMED,
            reviewer_reference="owner:integration-test",
            rationale="The provider page was checked against the source's official call details.",
            decided_at=now,
        )

        async with session_factory() as session, session.begin():
            repository = SqlAlchemyOpportunityPageVerificationRepository(session)
            await repository.add_verification(verification)
            await repository.add_review_decision(review)
            restored = await repository.get_verification(verification.verification_id)
            latest = await repository.get_latest_review_decision(verification.verification_id)
            history = await repository.list_for_opportunity(
                opportunity_id,
                limit=10,
                offset=0,
            )

        assert restored == verification
        assert latest == review
        assert history == (verification,)

        async with engine.connect() as connection:
            counts = await connection.execute(
                text(
                    "SELECT "
                    "(SELECT count(*) FROM opportunity_page_verifications "
                    "WHERE verification_id = :id), "
                    "(SELECT count(*) FROM opportunity_page_review_decisions "
                    "WHERE verification_id = :id)"
                ),
                {"id": verification.verification_id},
            )
            verification_count, decision_count = counts.one()
        assert verification_count == 1
        assert decision_count == 1

        # Verify that the database, not only the domain model, rejects a machine
        # observation that claims human confirmation as its own status.
        with pytest.raises(IntegrityError):
            async with engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO opportunity_page_verifications "
                        "(verification_id, opportunity_id, opportunity_version, requested_url, "
                        "destination_host, operator_source_id, page_source_item_id, "
                        "page_source_item_version, status, status_reason, observed_at) "
                        "VALUES (:verification_id, :opportunity_id, 1, :url, :host, :operator_id, "
                        ":page_id, 1, 'CONFIRMED', 'SHOULD_NOT_BE_MACHINE_CONFIRMED', :now)"
                    ),
                    {
                        "verification_id": uuid4(),
                        "opportunity_id": opportunity_id,
                        "url": page_url,
                        "host": "funder.example.test",
                        "operator_id": operator_source_id,
                        "page_id": page_source_item_id,
                        "now": now,
                    },
                )
    finally:
        # The database name was checked to end in *_test before any cleanup.
        await _clean_dedicated_test_database(engine)
        await engine.dispose()


@pytest.mark.asyncio
async def test_worker_page_inspection_persists_snapshot_and_unconfirmed_verification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise worker orchestration, current governance, ingestion, and review records."""
    from collections.abc import Iterable
    from datetime import timedelta
    from typing import cast

    from opportunity_agent.application.ports.connectors.source_connector_registry import (
        SourceConnectorRegistry,
    )
    from opportunity_agent.application.ports.integrations import OfficialPageSnapshot
    from opportunity_agent.messaging import source_connector_task_service as task_module
    from opportunity_agent.messaging.source_connector_task_service import SourceConnectorTaskService
    from opportunity_agent.persistence.repositories.opportunity_page_verifications import (
        SqlAlchemyOpportunityPageVerificationRepository,
    )

    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )

    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail("Worker integration test requires a dedicated *_test PostgreSQL database.")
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
    await _clean_dedicated_test_database(engine)
    now = datetime.now(UTC)
    opportunity_id = new_entity_id()
    operator_source_id = new_entity_id()
    discovery_source_id = new_entity_id()
    discovery_item_id = new_entity_id()
    page_url = "https://funder.example.test/calls/summer-research"
    allowed_hosts: list[tuple[str, ...]] = []

    class FakePageFetcher:
        def __init__(self, *, allowed_hosts: Iterable[str]) -> None:
            hosts = tuple(allowed_hosts)
            allowed_hosts_list.append(hosts)

        async def fetch(self, requested_url: str) -> OfficialPageSnapshot:
            assert requested_url == page_url
            return OfficialPageSnapshot(
                requested_url=requested_url,
                final_url=requested_url,
                status_code=200,
                content_type="text/html",
                fetched_at=now,
                title="Summer research fellowship",
                description="A funded research opportunity for students.",
                visible_text="Applications are open until the end of March.",
                links=(("Apply now", "https://funder.example.test/apply"),),
                bytes_received=640,
            )

        async def aclose(self) -> None:
            return None

    allowed_hosts_list = allowed_hosts
    monkeypatch.setattr(task_module, "OfficialOpportunityPageFetcher", FakePageFetcher)

    try:
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO canonical_opportunities "
                    "(opportunity_id, current_version, current_status, created_at) "
                    "VALUES (:id, 1, 'CANDIDATE', :now)"
                ),
                {"id": opportunity_id, "now": now},
            )
            await connection.execute(
                text(
                    "INSERT INTO canonical_opportunity_versions "
                    "(opportunity_id, version, status, title, category, application_url, "
                    "updated_at) "
                    "VALUES (:id, 1, 'CANDIDATE', 'Summer research fellowship', "
                    "'RESEARCH', :url, :now)"
                ),
                {"id": opportunity_id, "url": page_url, "now": now},
            )
            await connection.execute(
                text(
                    "INSERT INTO source_authorizations "
                    "(source_id, current_version, current_status, created_at) "
                    "VALUES (:id, 1, 'APPROVED', :now)"
                ),
                {"id": operator_source_id, "now": now},
            )
            await connection.execute(
                text(
                    "INSERT INTO source_authorization_versions "
                    "(source_id, version, governance_status, source_name, approved_scope, "
                    "approved_hosts, policy_reference, policy_version, reviewed_at, review_due_at, "
                    "recorded_at, decided_by, change_reason) "
                    "VALUES (:id, 1, 'APPROVED', 'Page inspection operator', "
                    "CAST(:scope AS jsonb), CAST(:hosts AS jsonb), :policy_reference, "
                    ":policy_version, :now, :review_due_at, :now, 'integration-test', "
                    "'Seed exact page inspection permissions')"
                ),
                {
                    "id": operator_source_id,
                    "scope": json.dumps(
                        [
                            {
                                "access_method": "PUBLIC_WEB_PAGE",
                                "operation": "FETCH_DETAILS",
                                "content_type": "text/html",
                                "purpose": "opportunity_verification",
                            },
                            {
                                "access_method": "PUBLIC_WEB_PAGE",
                                "operation": "STORE_CONTENT",
                                "content_type": "text/html",
                                "purpose": "opportunity_verification",
                            },
                        ]
                    ),
                    "hosts": json.dumps(["funder.example.test"]),
                    "policy_reference": "https://funder.example.test/terms",
                    "policy_version": "integration-v1",
                    "now": now,
                    "review_due_at": now + timedelta(days=30),
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO source_operational_states "
                    "(source_id, status, version, observed_at, observed_by, change_reason) "
                    "VALUES (:id, 'ENABLED', 1, :now, 'integration-test', 'Approved test fixture')"
                ),
                {"id": operator_source_id, "now": now},
            )

        service = SourceConnectorTaskService(
            cast(SourceConnectorRegistry, object()),
            session_factory,
        )
        await service.inspect_application_page(
            opportunity_id=opportunity_id,
            opportunity_version=1,
            application_url=page_url,
            discovery_source_id=discovery_source_id,
            source_item_id=discovery_item_id,
        )

        async with session_factory() as session, session.begin():
            verification_repository = SqlAlchemyOpportunityPageVerificationRepository(session)
            verifications = await verification_repository.list_for_opportunity(
                opportunity_id,
                limit=10,
                offset=0,
            )
        assert len(verifications) == 1
        verification = verifications[0]
        assert verification.status is PageInspectionStatus.UNCONFIRMED
        assert verification.status_reason == "FETCH_SUCCEEDED_REQUIRES_HUMAN_REVIEW"
        assert verification.operator_source_id == operator_source_id
        assert verification.page_source_item_id is not None
        assert verification.page_source_item_version == 1
        assert allowed_hosts == [("funder.example.test",)]

        async with engine.connect() as connection:
            page_item = await connection.execute(
                text(
                    "SELECT title, normalized_text, content_type "
                    "FROM source_item_versions "
                    "WHERE source_item_id = :id AND version = :version"
                ),
                {
                    "id": verification.page_source_item_id,
                    "version": verification.page_source_item_version,
                },
            )
            page_item_row = page_item.one()
            observation_count = await connection.scalar(
                text(
                    "SELECT count(*) FROM source_item_observations "
                    "WHERE source_item_id = :id AND source_item_version = :version"
                ),
                {
                    "id": verification.page_source_item_id,
                    "version": verification.page_source_item_version,
                },
            )
        assert page_item_row.title == "Summer research fellowship"
        assert page_item_row.normalized_text == "Applications are open until the end of March."
        assert page_item_row.content_type == "text/html"
        assert observation_count == 1
    finally:
        await _clean_dedicated_test_database(engine)
        await engine.dispose()
