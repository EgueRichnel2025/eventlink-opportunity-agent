"""Real PostgreSQL coverage for durable source discovery pagination cursors."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command as alembic_command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url

from opportunity_agent.application.contracts.source_discovery_cursor import SourceDiscoveryCursor
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.errors import PersistenceConcurrencyConflict
from opportunity_agent.persistence.repositories.source_discovery_cursors import (
    SqlAlchemySourceDiscoveryCursorRepository,
)

BACKEND_ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.asyncio
async def test_postgres_discovery_cursor_is_durable_and_compare_and_swap_protected() -> None:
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
    query_fingerprint = "a" * 64
    page_fingerprint = "b" * 64
    now = datetime.now(UTC)
    try:
        async with engine.connect() as connection:
            version_column_length = await connection.scalar(
                text(
                    "SELECT character_maximum_length "
                    "FROM information_schema.columns "
                    "WHERE table_schema = current_schema() "
                    "AND table_name = 'alembic_version' AND column_name = 'version_num'"
                )
            )
        assert version_column_length == 128

        async with engine.begin() as connection:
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
                    "VALUES (:source_id, 1, 'APPROVED', 'Cursor integration source', "
                    "CAST('[]' AS jsonb), 'https://example.test/policy', 'test-v1', "
                    ":reviewed_at, :review_due_at, :recorded_at, 'integration-test', "
                    "'Seed an approved source for cursor foreign key')"
                ),
                {
                    "source_id": source_id,
                    "reviewed_at": now,
                    "review_due_at": now + timedelta(days=30),
                    "recorded_at": now,
                },
            )

        first_cursor = SourceDiscoveryCursor(
            source_id=source_id,
            query_fingerprint=query_fingerprint,
            next_start_record_num=10,
            total_results=804,
            last_page_start_record_num=0,
            last_page_size=10,
            last_page_fingerprint=page_fingerprint,
            updated_at=now,
            next_cursor_token="opaque-page-2",
        )
        async with session_factory() as session, session.begin():
            repository = SqlAlchemySourceDiscoveryCursorRepository(session)
            assert await repository.get_current(source_id, query_fingerprint) is None
            await repository.advance(first_cursor, expected_start_record_num=0)

        async with session_factory() as session, session.begin():
            repository = SqlAlchemySourceDiscoveryCursorRepository(session)
            stored = await repository.get_current(source_id, query_fingerprint)
            assert stored == first_cursor

        stale_cursor = SourceDiscoveryCursor(
            source_id=source_id,
            query_fingerprint=query_fingerprint,
            next_start_record_num=20,
            total_results=804,
            last_page_start_record_num=10,
            last_page_size=10,
            last_page_fingerprint="c" * 64,
            updated_at=now + timedelta(seconds=1),
        )
        with pytest.raises(PersistenceConcurrencyConflict):
            async with session_factory() as session, session.begin():
                repository = SqlAlchemySourceDiscoveryCursorRepository(session)
                await repository.advance(stale_cursor, expected_start_record_num=0)

        next_cursor = SourceDiscoveryCursor(
            source_id=source_id,
            query_fingerprint=query_fingerprint,
            next_start_record_num=20,
            total_results=804,
            last_page_start_record_num=10,
            last_page_size=10,
            last_page_fingerprint="c" * 64,
            updated_at=now + timedelta(seconds=2),
            next_cursor_token="opaque-page-3",
        )
        async with session_factory() as session, session.begin():
            repository = SqlAlchemySourceDiscoveryCursorRepository(session)
            await repository.advance(
                next_cursor,
                expected_start_record_num=10,
                expected_cursor_token="opaque-page-2",
            )

        async with session_factory() as session, session.begin():
            repository = SqlAlchemySourceDiscoveryCursorRepository(session)
            stored = await repository.get_current(source_id, query_fingerprint)
            assert stored == next_cursor
            assert stored.next_cursor_token == "opaque-page-3"

        competing_cursors = (
            SourceDiscoveryCursor(
                source_id=source_id,
                query_fingerprint=query_fingerprint,
                next_start_record_num=30,
                total_results=804,
                last_page_start_record_num=20,
                last_page_size=10,
                last_page_fingerprint="d" * 64,
                updated_at=now + timedelta(seconds=3),
                next_cursor_token="opaque-page-4a",
            ),
            SourceDiscoveryCursor(
                source_id=source_id,
                query_fingerprint=query_fingerprint,
                next_start_record_num=40,
                total_results=804,
                last_page_start_record_num=20,
                last_page_size=20,
                last_page_fingerprint="e" * 64,
                updated_at=now + timedelta(seconds=4),
                next_cursor_token="opaque-page-4b",
            ),
        )
        start_together = asyncio.Barrier(2)

        async def try_advance(cursor: SourceDiscoveryCursor) -> bool:
            try:
                async with session_factory() as session, session.begin():
                    await start_together.wait()
                    repository = SqlAlchemySourceDiscoveryCursorRepository(session)
                    await repository.advance(
                        cursor, expected_start_record_num=20, expected_cursor_token="opaque-page-3"
                    )
            except PersistenceConcurrencyConflict:
                return False
            return True

        outcomes = await asyncio.gather(*(try_advance(cursor) for cursor in competing_cursors))
        assert sorted(outcomes) == [False, True]
        async with session_factory() as session, session.begin():
            repository = SqlAlchemySourceDiscoveryCursorRepository(session)
            stored = await repository.get_current(source_id, query_fingerprint)
            assert stored is not None
            assert stored.next_start_record_num in {30, 40}
    finally:
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM source_discovery_cursors WHERE source_id = :source_id"),
                {"source_id": source_id},
            )
            # The authorization's current-version FK is deferred. Move its pointer
            # away from version one, then remove the version and its source owner.
            await connection.execute(
                text(
                    "UPDATE source_authorizations "
                    "SET current_version = 2, current_status = 'REJECTED' "
                    "WHERE source_id = :source_id"
                ),
                {"source_id": source_id},
            )
            await connection.execute(
                text("DELETE FROM source_authorization_versions WHERE source_id = :source_id"),
                {"source_id": source_id},
            )
            await connection.execute(
                text("DELETE FROM source_authorizations WHERE source_id = :source_id"),
                {"source_id": source_id},
            )
        await engine.dispose()
