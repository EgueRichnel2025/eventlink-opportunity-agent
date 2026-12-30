"""Application tests for recording source connector-health observations."""

from datetime import UTC, datetime
from typing import Self

import pytest

from opportunity_agent.application.contracts.commands import RecordSourceOperationalStatusCommand
from opportunity_agent.application.ports.repositories.errors import RepositoryConcurrencyConflict
from opportunity_agent.application.use_cases.source_governance import RecordSourceOperationalStatus
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)


class MemoryOperationalStateRepository:
    def __init__(self) -> None:
        self.records: dict[EntityId, SourceOperationalState] = {}

    async def get_current(self, source_id: EntityId) -> SourceOperationalState | None:
        return self.records.get(source_id)

    async def add_initial(self, state: SourceOperationalState) -> None:
        if state.source_id in self.records:
            raise RuntimeError("duplicate operational state")
        self.records[state.source_id] = state

    async def update(
        self, state: SourceOperationalState, *, expected_previous_version: int
    ) -> None:
        current = self.records[state.source_id]
        if current.version != expected_previous_version:
            raise RepositoryConcurrencyConflict("stale operational state")
        self.records[state.source_id] = state


class MemoryUnitOfWork:
    def __init__(self) -> None:
        self.source_operational_states = MemoryOperationalStateRepository()
        self.commit_count = 0
        self.rollback_count = 0

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if exc_type is not None:
            self.rollback_count += 1

    async def commit(self) -> None:
        self.commit_count += 1


@pytest.mark.asyncio
async def test_first_health_observation_is_persisted_as_version_one() -> None:
    unit_of_work = MemoryUnitOfWork()
    source_id = new_entity_id()

    result = await RecordSourceOperationalStatus(unit_of_work).execute(
        RecordSourceOperationalStatusCommand(
            source_id=source_id,
            operational_status=OperationalStatus.ENABLED,
            observed_by="connector-health-monitor",
            change_reason="The official feed responded to its health check.",
        )
    )

    assert result.state.source_id == source_id
    assert result.state.status is OperationalStatus.ENABLED
    assert result.state.version == 1
    assert result.state.observed_at.tzinfo is not None
    assert unit_of_work.source_operational_states.records[source_id] == result.state
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_new_health_observation_advances_version_without_governance_revision() -> None:
    unit_of_work = MemoryUnitOfWork()
    source_id = new_entity_id()
    first = SourceOperationalState(
        source_id=source_id,
        status=OperationalStatus.ENABLED,
        version=1,
        observed_at=datetime.now(UTC),
        observed_by="connector-health-monitor",
        change_reason="Initial healthy response.",
    )
    unit_of_work.source_operational_states.records[source_id] = first

    result = await RecordSourceOperationalStatus(unit_of_work).execute(
        RecordSourceOperationalStatusCommand(
            source_id=source_id,
            operational_status=OperationalStatus.RATE_LIMITED,
            observed_by="connector-health-monitor",
            change_reason="Provider returned a rate-limit response.",
        )
    )

    assert result.state.version == 2
    assert result.state.status is OperationalStatus.RATE_LIMITED
    assert result.state.observed_by == "connector-health-monitor"
    assert unit_of_work.source_operational_states.records[source_id] == result.state
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_health_observation_failure_does_not_commit() -> None:
    unit_of_work = MemoryUnitOfWork()
    source_id = new_entity_id()

    class FailingRepository(MemoryOperationalStateRepository):
        async def add_initial(self, state: SourceOperationalState) -> None:
            raise RuntimeError("source is not registered")

    unit_of_work.source_operational_states = FailingRepository()
    with pytest.raises(RuntimeError, match="not registered"):
        await RecordSourceOperationalStatus(unit_of_work).execute(
            RecordSourceOperationalStatusCommand(
                source_id=source_id,
                operational_status=OperationalStatus.ENABLED,
                observed_by="connector-health-monitor",
                change_reason="Health check completed.",
            )
        )

    assert unit_of_work.commit_count == 0
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_concurrent_operational_observation_reloads_and_retries_latest_version() -> None:
    unit_of_work = MemoryUnitOfWork()
    source_id = new_entity_id()
    first = SourceOperationalState(
        source_id=source_id,
        status=OperationalStatus.ENABLED,
        version=1,
        observed_at=datetime.now(UTC),
        observed_by="connector-health-monitor",
        change_reason="Initial healthy response.",
    )

    class ConcurrentUpdateRepository(MemoryOperationalStateRepository):
        conflict_once = True

        async def update(
            self, state: SourceOperationalState, *, expected_previous_version: int
        ) -> None:
            if self.conflict_once:
                self.conflict_once = False
                self.records[state.source_id] = SourceOperationalState(
                    source_id=state.source_id,
                    status=OperationalStatus.DEGRADED,
                    version=expected_previous_version + 1,
                    observed_at=datetime.now(UTC),
                    observed_by="concurrent-health-monitor",
                    change_reason="Concurrent observation won the first write.",
                )
                raise RepositoryConcurrencyConflict("stale operational state")
            await super().update(state, expected_previous_version=expected_previous_version)

    repository = ConcurrentUpdateRepository()
    repository.records[source_id] = first
    unit_of_work.source_operational_states = repository

    result = await RecordSourceOperationalStatus(unit_of_work).execute(
        RecordSourceOperationalStatusCommand(
            source_id=source_id,
            operational_status=OperationalStatus.RATE_LIMITED,
            observed_by="connector-health-monitor",
            change_reason="Provider returned a rate-limit response.",
        )
    )

    assert result.state.version == 3
    assert result.state.status is OperationalStatus.RATE_LIMITED
    assert repository.records[source_id] == result.state
    assert unit_of_work.rollback_count == 1
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_repeated_operational_state_conflicts_stop_after_bounded_retries() -> None:
    unit_of_work = MemoryUnitOfWork()
    source_id = new_entity_id()
    unit_of_work.source_operational_states.records[source_id] = SourceOperationalState(
        source_id=source_id,
        status=OperationalStatus.ENABLED,
        version=1,
        observed_at=datetime.now(UTC),
        observed_by="connector-health-monitor",
        change_reason="Initial healthy response.",
    )

    class AlwaysConflictingRepository(MemoryOperationalStateRepository):
        async def update(
            self, state: SourceOperationalState, *, expected_previous_version: int
        ) -> None:
            raise RepositoryConcurrencyConflict("persistent write contention")

    repository = AlwaysConflictingRepository()
    repository.records[source_id] = SourceOperationalState(
        source_id=source_id,
        status=OperationalStatus.ENABLED,
        version=1,
        observed_at=datetime.now(UTC),
        observed_by="connector-health-monitor",
        change_reason="Initial healthy response.",
    )
    unit_of_work.source_operational_states = repository

    with pytest.raises(RepositoryConcurrencyConflict, match="persistent write contention"):
        await RecordSourceOperationalStatus(unit_of_work).execute(
            RecordSourceOperationalStatusCommand(
                source_id=source_id,
                operational_status=OperationalStatus.RATE_LIMITED,
                observed_by="connector-health-monitor",
                change_reason="Provider returned a rate-limit response.",
            )
        )

    assert unit_of_work.rollback_count == 3
    assert unit_of_work.commit_count == 0
