"""Persistence contracts for Jobicy status synchronization."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql

from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.jobicy_api_connector import JobicyListingStatus
from opportunity_agent.persistence.repositories.jobicy_listing_statuses import (
    SqlAlchemyJobicyListingStatusRepository,
)


@pytest.mark.asyncio
async def test_list_external_job_ids_uses_stable_numeric_keyset_pagination() -> None:
    source_id = new_entity_id()
    scalars = SimpleNamespace(all=Mock(return_value=["9", "20", "101", "not-numeric"]))
    scalar_result = SimpleNamespace(scalars=Mock(return_value=scalars))
    session = SimpleNamespace(execute=AsyncMock(return_value=scalar_result))
    repository = SqlAlchemyJobicyListingStatusRepository(session)

    result = await repository.list_external_job_ids(source_id, after_job_id=8, limit=50)

    statement = session.execute.await_args.args[0]
    compiled = statement.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"literal_binds": True},
    )
    assert result == (9, 20, 101)
    assert "CAST(source_items.external_item_id AS BIGINT) > 8" in str(compiled)
    assert "jobicy-public-jobs-api-v1" in str(compiled)
    assert "ORDER BY CAST(source_items.external_item_id AS BIGINT)" in str(compiled)


@pytest.mark.asyncio
async def test_record_statuses_upserts_projection_and_appends_history() -> None:
    source_id = new_entity_id()
    session = SimpleNamespace(add_all=Mock(), execute=AsyncMock())
    repository = SqlAlchemyJobicyListingStatusRepository(session)
    checked_at = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)

    await repository.record_statuses(
        source_id,
        {
            101: JobicyListingStatus.ACTIVE,
            202: JobicyListingStatus.CLOSED,
            303: JobicyListingStatus.UNKNOWN,
        },
        checked_at=checked_at,
    )

    history = session.add_all.call_args.args[0]
    assert len(history) == 3
    assert {item.external_job_id: item.status for item in history} == {
        "101": "active",
        "202": "closed",
        "303": "unknown",
    }
    statement = session.execute.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    assert "ON CONFLICT (source_id, external_job_id) DO UPDATE" in str(compiled)
    assert "jobicy_listing_statuses" in str(compiled)


@pytest.mark.asyncio
async def test_record_statuses_rejects_naive_timestamp() -> None:
    repository = SqlAlchemyJobicyListingStatusRepository(SimpleNamespace())
    with pytest.raises(ValueError, match="timezone-aware"):
        await repository.record_statuses(
            new_entity_id(),
            {101: JobicyListingStatus.ACTIVE},
            checked_at=datetime(2026, 12, 31, 12, 0),
        )
