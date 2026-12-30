"""Persistence tests for the latest source operational state."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from opportunity_agent.application.ports.repositories.errors import RepositoryConcurrencyConflict
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)
from opportunity_agent.persistence.errors import (
    PersistenceMappingError,
    PersistenceResourceNotFound,
)
from opportunity_agent.persistence.models.source_governance import (
    SourceOperationalStateModel,
)
from opportunity_agent.persistence.repositories.source_operational_states import (
    SqlAlchemySourceOperationalStateRepository,
    _state_from_model,
)

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)


def make_state(*, source_id=None, status=OperationalStatus.ENABLED, version=1):
    return SourceOperationalState(
        source_id=source_id or new_entity_id(),
        status=status,
        version=version,
        observed_at=NOW,
        observed_by="connector-health-monitor",
        change_reason="Provider health observation.",
    )


def model_for(state: SourceOperationalState) -> SourceOperationalStateModel:
    return SourceOperationalStateModel(
        source_id=state.source_id,
        status=state.status.value,
        version=state.version,
        observed_at=state.observed_at,
        observed_by=state.observed_by,
        change_reason=state.change_reason,
    )


def test_operational_state_model_mapping_round_trips() -> None:
    state = make_state()
    assert _state_from_model(model_for(state)) == state


def test_operational_state_mapping_rejects_unknown_status() -> None:
    model = model_for(make_state())
    model.status = "UNKNOWN"
    with pytest.raises(PersistenceMappingError, match="cannot be reconstructed"):
        _state_from_model(model)


def test_operational_state_mapping_rejects_invalid_persisted_timestamp() -> None:
    model = model_for(make_state())
    model.observed_at = datetime(2026, 12, 15, 12, 0)
    with pytest.raises(PersistenceMappingError, match="cannot be reconstructed"):
        _state_from_model(model)


def test_operational_state_table_ddl_contains_status_version_and_audit_checks() -> None:
    ddl = str(
        CreateTable(SourceOperationalStateModel.__table__).compile(dialect=postgresql.dialect())
    )
    assert "status IN" in ddl
    assert "version >= 1" in ddl
    assert "observed_by" in ddl
    assert "change_reason" in ddl
    assert "FOREIGN KEY(source_id) REFERENCES source_authorizations" in ddl


@pytest.mark.asyncio
async def test_add_initial_requires_registered_source_and_persists_state() -> None:
    state = make_state()
    results = [
        SimpleNamespace(scalar_one_or_none=Mock(return_value=None)),
        SimpleNamespace(scalar_one_or_none=Mock(return_value=state.source_id)),
    ]
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=results),
        add=Mock(),
        flush=AsyncMock(),
    )

    await SqlAlchemySourceOperationalStateRepository(session).add_initial(state)

    inserted = session.add.call_args.args[0]
    assert isinstance(inserted, SourceOperationalStateModel)
    assert inserted.status == "ENABLED"
    assert inserted.version == 1
    assert inserted.observed_by == "connector-health-monitor"
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_add_initial_rejects_unregistered_source() -> None:
    state = make_state()
    results = [
        SimpleNamespace(scalar_one_or_none=Mock(return_value=None)),
        SimpleNamespace(scalar_one_or_none=Mock(return_value=None)),
    ]
    session = SimpleNamespace(execute=AsyncMock(side_effect=results), add=Mock(), flush=AsyncMock())

    with pytest.raises(PersistenceResourceNotFound):
        await SqlAlchemySourceOperationalStateRepository(session).add_initial(state)

    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_add_initial_rejects_duplicate_operational_state() -> None:
    state = make_state()
    result = SimpleNamespace(scalar_one_or_none=Mock(return_value=state.source_id))
    session = SimpleNamespace(execute=AsyncMock(return_value=result), add=Mock(), flush=AsyncMock())

    with pytest.raises(RepositoryConcurrencyConflict, match="already has"):
        await SqlAlchemySourceOperationalStateRepository(session).add_initial(state)

    session.execute.assert_awaited_once()
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_update_replaces_snapshot_after_locked_version_check() -> None:
    first = make_state()
    model = model_for(first)
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=model))
        ),
        flush=AsyncMock(),
    )
    next_state = make_state(source_id=first.source_id, status=OperationalStatus.DEGRADED, version=2)

    await SqlAlchemySourceOperationalStateRepository(session).update(
        next_state, expected_previous_version=1
    )

    statement = session.execute.await_args.args[0]
    assert statement._for_update_arg is not None
    assert model.status == "DEGRADED"
    assert model.version == 2
    assert session.flush.awaited_once


@pytest.mark.asyncio
async def test_update_rejects_stale_version() -> None:
    first = make_state()
    model = model_for(first)
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=model))
        ),
        flush=AsyncMock(),
    )

    with pytest.raises(RepositoryConcurrencyConflict):
        await SqlAlchemySourceOperationalStateRepository(session).update(
            make_state(source_id=first.source_id, version=2),
            expected_previous_version=0,
        )

    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_requires_existing_operational_state() -> None:
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=None))),
        flush=AsyncMock(),
    )

    with pytest.raises(PersistenceResourceNotFound):
        await SqlAlchemySourceOperationalStateRepository(session).update(
            make_state(version=2), expected_previous_version=1
        )

    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_current_many_returns_only_existing_states_in_stable_order() -> None:
    first = make_state()
    second = make_state(status=OperationalStatus.DEGRADED)
    models = sorted(
        [model_for(first), model_for(second)],
        key=lambda model: str(model.source_id),
    )
    scalar_result = SimpleNamespace(all=Mock(return_value=models))
    result = SimpleNamespace(scalars=Mock(return_value=scalar_result))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))

    states = await SqlAlchemySourceOperationalStateRepository(session).get_current_many(
        (first.source_id, second.source_id, first.source_id)
    )

    assert states == tuple(_state_from_model(model) for model in models)
    statement = session.execute.await_args.args[0]
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert " IN " in sql
    assert "ORDER BY" in sql


@pytest.mark.asyncio
async def test_get_current_many_returns_empty_without_database_call() -> None:
    session = SimpleNamespace(execute=AsyncMock())

    states = await SqlAlchemySourceOperationalStateRepository(session).get_current_many(())

    assert states == ()
    session.execute.assert_not_awaited()
