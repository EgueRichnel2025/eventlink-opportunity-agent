"""Real PostgreSQL coverage for version-linked opportunity page observations and reviews."""

from __future__ import annotations

import asyncio
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command as alembic_command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageReviewDecision,
    OpportunityPageVerification,
    PageInspectionStatus,
    PageReviewDecisionType,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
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
    page_source_item_id = new_entity_id()
    now = datetime.now(UTC)
    page_url = "https://funder.example.test/calls/summer-research"
    try:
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
                    "recorded_at, decided_by, change_reason) "
                    "VALUES (:id, 1, 'APPROVED', 'Page review integration operator', "
                    "CAST(:scope AS jsonb), CAST(:hosts AS jsonb), :policy_reference, "
                    ":policy_version, :now, :now, 'integration-test', "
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
                },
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
        assert len(exact_matches) == 1
        assert exact_matches[0].authorization.source_id == operator_source_id
        assert exact_matches[0].authorization.approved_hosts == frozenset({"funder.example.test"})
        assert subdomain_matches == ()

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
        await engine.dispose()
