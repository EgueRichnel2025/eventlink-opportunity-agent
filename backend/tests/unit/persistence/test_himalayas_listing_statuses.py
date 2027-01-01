"""Persistence contracts for Himalayas listing status synchronization."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql

from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.himalayas_remote_jobs_api_connector import (
    HimalayasListingStatus,
)
from opportunity_agent.persistence.repositories.himalayas_listing_statuses import (
    SqlAlchemyHimalayasListingStatusRepository,
)


@pytest.mark.asyncio
async def test_list_external_job_ids_returns_only_unchecked_or_stale_rows() -> None:
    source_id = new_entity_id()
    scalars = SimpleNamespace(all=Mock(return_value=["aflatoun-international/open-role"]))
    scalar_result = SimpleNamespace(scalars=Mock(return_value=scalars))
    session = SimpleNamespace(execute=AsyncMock(return_value=scalar_result))
    repository = SqlAlchemyHimalayasListingStatusRepository(session)
    stale_before = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)

    result = await repository.list_external_job_ids(
        source_id,
        stale_before=stale_before,
        limit=20,
    )

    statement = session.execute.await_args.args[0]
    compiled = statement.compile(
        dialect=postgresql.dialect(),
        compile_kwargs={"literal_binds": True},
    )
    sql = str(compiled)
    assert result == ("aflatoun-international/open-role",)
    assert "himalayas-remote-jobs-public-api-v1" in sql
    assert "himalayas_listing_statuses" in sql
    assert "checked_at < '2026-12-30 12:00:00+00:00'" in sql
    assert "ORDER BY source_items.external_item_id" in sql
    assert "LIMIT 20" in sql


@pytest.mark.asyncio
async def test_record_statuses_upserts_projection_and_appends_history() -> None:
    source_id = new_entity_id()
    session = SimpleNamespace(add_all=Mock(), execute=AsyncMock())
    repository = SqlAlchemyHimalayasListingStatusRepository(session)
    checked_at = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)

    await repository.record_statuses(
        source_id,
        {
            "aflatoun-international/open-role": HimalayasListingStatus.ACTIVE,
            "aflatoun-international/closed-role": HimalayasListingStatus.CLOSED,
        },
        checked_at=checked_at,
    )

    history = session.add_all.call_args.args[0]
    assert len(history) == 2
    assert {item.external_job_id: item.status for item in history} == {
        "aflatoun-international/open-role": "active",
        "aflatoun-international/closed-role": "closed",
    }
    statement = session.execute.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    assert "ON CONFLICT (source_id, external_job_id) DO UPDATE" in str(compiled)
    assert "himalayas_listing_statuses" in str(compiled)


@pytest.mark.asyncio
async def test_record_statuses_rejects_naive_timestamp() -> None:
    repository = SqlAlchemyHimalayasListingStatusRepository(SimpleNamespace())
    with pytest.raises(ValueError, match="timezone-aware"):
        await repository.record_statuses(
            new_entity_id(),
            {"aflatoun-international/open-role": HimalayasListingStatus.ACTIVE},
            checked_at=datetime(2026, 12, 31, 12, 0),
        )
