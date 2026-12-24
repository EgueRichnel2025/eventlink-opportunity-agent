"""Real PostgreSQL coverage for immutable official-provider page review evidence."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command as alembic_command
from alembic.config import Config
from sqlalchemy import select, text
from sqlalchemy.engine import make_url

from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.official_verification.entities import (
    OfficialFactComparisonStatus,
    OfficialOpportunityPageReview,
    OfficialPageFact,
    OfficialPageFactAssessment,
    OfficialPageFactComparison,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.models import OfficialOpportunityPageReviewModel
from opportunity_agent.persistence.repositories.catalog import SqlAlchemySourceItemRepository
from opportunity_agent.persistence.transactions.official_page_review_unit_of_work import (
    SqlAlchemyOfficialPageReviewUnitOfWork,
)

BACKEND_ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.asyncio
async def test_postgres_official_page_review_round_trip_preserves_auditable_evidence() -> None:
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
    official_source_id = new_entity_id()
    rss_source_id = new_entity_id()
    review_id = new_entity_id()
    now = datetime.now(UTC)
    review_url = "https://provider.integration.example/opportunities/fellowship"
    feed_url = "https://aggregator.integration.example/feed.xml"
    source_item = SourceItem.create(
        identity=SourceIdentity(
            source_id=rss_source_id,
            external_item_id="integration-official-page-review",
            canonical_url=feed_url,
        ),
        provenance=SourceProvenance(
            source_id=rss_source_id,
            connector_id="integration-rss-v1",
            original_url=feed_url,
            retrieved_at=now,
        ),
        content_fingerprint="a" * 64,
        title="Integration fellowship publication",
        snippet="Application deadline: 15 March 2027",
        content_type="application/rss+xml",
    )
    source_item_id = source_item.source_item_id

    try:
        async with engine.begin() as connection:
            for source_id, source_name in (
                (official_source_id, "Integration official provider"),
                (rss_source_id, "Integration RSS aggregator"),
            ):
                await connection.execute(
                    text(
                        "INSERT INTO source_authorizations "
                        "(source_id, current_version, current_status, created_at) "
                        "VALUES (:source_id, 1, 'APPROVED', :created_at)"
                    ),
                    {"source_id": source_id, "created_at": now},
                )
                await connection.execute(
                    text(
                        "INSERT INTO source_authorization_versions "
                        "(source_id, version, governance_status, source_name, approved_scope, "
                        "policy_reference, policy_version, reviewed_at, review_due_at, "
                        "recorded_at, decided_by, change_reason) "
                        "VALUES (:source_id, 1, 'APPROVED', :source_name, CAST('[]' AS jsonb), "
                        "'https://integration.example/policy', 'integration-test-v1', "
                        ":reviewed_at, :review_due_at, :recorded_at, 'integration-test', "
                        "'Seed source authorization for page review persistence test')"
                    ),
                    {
                        "source_id": source_id,
                        "source_name": source_name,
                        "reviewed_at": now,
                        "review_due_at": now + timedelta(days=30),
                        "recorded_at": now,
                    },
                )

        async with session_factory() as session, session.begin():
            await SqlAlchemySourceItemRepository(session).add_initial(source_item)

        fact = OfficialPageFact(
            field_path="application.deadline",
            value=date(2027, 3, 15),
            quote="Application deadline: 15 March 2027",
            source_url=review_url,
            observed_at=now,
            locator="body_text",
        )
        review = OfficialOpportunityPageReview(
            review_id=review_id,
            official_source_id=official_source_id,
            rss_source_id=rss_source_id,
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            requested_url=review_url,
            expected_hostname="provider.integration.example",
            final_url=review_url,
            fetched_at=now,
            reviewed_at=now + timedelta(seconds=1),
            http_status=200,
            content_type="text/html",
            bytes_received=4096,
            official_analyzer_version="official-provider-labelled-facts-v1",
            rss_analyzer_version="rss-labelled-metadata-v1",
            rss_prompt_version="not_applicable_deterministic_extractor",
            rss_schema_version="rss-opportunity-assertions-v1",
            official_assessments=(
                OfficialPageFactAssessment(
                    field_path="application.deadline",
                    status=AssertionStatus.EXPLICIT,
                    facts=(fact,),
                ),
            ),
            comparisons=(
                OfficialPageFactComparison(
                    field_path="application.deadline",
                    status=OfficialFactComparisonStatus.MATCH,
                    rss_value=date(2027, 3, 15),
                    official_value=date(2027, 3, 15),
                    reason="normalized_explicit_values_match",
                ),
            ),
        )

        async with SqlAlchemyOfficialPageReviewUnitOfWork(session_factory) as transaction:
            await transaction.official_page_reviews.add(review)
            await transaction.commit()

        async with session_factory() as session:
            persisted = await session.scalar(
                select(OfficialOpportunityPageReviewModel).where(
                    OfficialOpportunityPageReviewModel.review_id == review_id
                )
            )

        assert persisted is not None
        assert persisted.source_item_id == source_item.source_item_id
        assert persisted.source_item_version == source_item.version
        assert persisted.requested_url == review_url
        assert persisted.final_url == review_url
        assert persisted.official_assessments[0]["field_path"] == "application.deadline"
        persisted_fact = persisted.official_assessments[0]["facts"][0]
        assert persisted_fact["value_type"] == "date"
        assert persisted_fact["value"] == "2027-03-15"
        assert persisted_fact["quote"] == "Application deadline: 15 March 2027"
        assert persisted.comparisons == [
            {
                "field_path": "application.deadline",
                "status": "match",
                "reason": "normalized_explicit_values_match",
            }
        ]
        assert "visible_text" not in persisted.__table__.columns
        assert "raw_html" not in persisted.__table__.columns
    finally:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM official_opportunity_page_reviews WHERE review_id = :review_id"),
                {"review_id": review_id},
            )
            # These two aggregate roots have deferred current-version pointers
            # and RESTRICT child foreign keys. Move each pointer off version 1
            # before removing the version and then its stable identity, all in
            # this same transaction so no dangling pointer can commit.
            await connection.execute(
                text(
                    "UPDATE source_items SET current_version = current_version + 1 "
                    "WHERE source_item_id = :source_item_id"
                ),
                {"source_item_id": source_item_id},
            )
            await connection.execute(
                text("DELETE FROM source_item_versions WHERE source_item_id = :source_item_id"),
                {"source_item_id": source_item_id},
            )
            await connection.execute(
                text("DELETE FROM source_items WHERE source_item_id = :source_item_id"),
                {"source_item_id": source_item_id},
            )
            await connection.execute(
                text(
                    "UPDATE source_authorizations SET current_version = current_version + 1 "
                    "WHERE source_id IN (:official_source_id, :rss_source_id)"
                ),
                {
                    "official_source_id": official_source_id,
                    "rss_source_id": rss_source_id,
                },
            )
            await connection.execute(
                text(
                    "DELETE FROM source_authorization_versions "
                    "WHERE source_id IN (:official_source_id, :rss_source_id)"
                ),
                {
                    "official_source_id": official_source_id,
                    "rss_source_id": rss_source_id,
                },
            )
            await connection.execute(
                text(
                    "DELETE FROM source_authorizations "
                    "WHERE source_id IN (:official_source_id, :rss_source_id)"
                ),
                {
                    "official_source_id": official_source_id,
                    "rss_source_id": rss_source_id,
                },
            )
        await engine.dispose()
