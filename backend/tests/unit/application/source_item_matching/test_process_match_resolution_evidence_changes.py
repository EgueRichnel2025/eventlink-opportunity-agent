"""Tests for atomic processing of evidence-change outbox events."""

from datetime import UTC, datetime, timedelta
from typing import Self

import pytest

from opportunity_agent.application.contracts.commands import (
    ProcessMatchResolutionEvidenceChangesCommand,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    ProcessMatchResolutionEvidenceChanges,
)
from opportunity_agent.domain.matching import MatchResolutionEvidenceChange
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 25, 23, 30, tzinfo=UTC)


def make_event() -> MatchResolutionEvidenceChange:
    return MatchResolutionEvidenceChange.create(
        source_item_id=new_entity_id(),
        source_item_version=3,
        analyzer_version="extractor-v2",
        prompt_version="prompt-v1",
        schema_version="schema-v2",
        occurred_at=NOW - timedelta(minutes=1),
    )


class MemoryEvidenceChangeRepository:
    def __init__(self, events: tuple[MatchResolutionEvidenceChange, ...]) -> None:
        self.events = events
        self.list_calls: list[tuple[int, datetime]] = []
        self.processed: list[tuple[object, datetime]] = []

    async def list_pending(self, *, limit: int, occurred_before: datetime):
        self.list_calls.append((limit, occurred_before))
        return tuple(event for event in self.events if event.occurred_at <= occurred_before)[:limit]

    async def mark_processed(self, event_id, *, at: datetime) -> None:
        self.processed.append((event_id, at))


class MemoryResolutionCaseRepository:
    def __init__(self) -> None:
        self.wakeup_calls: list[tuple[MatchResolutionEvidenceChange, datetime]] = []

    async def wake_for_evidence_change(self, event, *, at: datetime) -> int:
        self.wakeup_calls.append((event, at))
        return 2


class MemoryMatchingUnitOfWork:
    def __init__(self, events: tuple[MatchResolutionEvidenceChange, ...]) -> None:
        self.match_resolution_evidence_changes = MemoryEvidenceChangeRepository(events)
        self.match_resolution_cases = MemoryResolutionCaseRepository()
        self.entered = False
        self.committed = False

    async def __aenter__(self) -> Self:
        self.entered = True
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True


@pytest.mark.asyncio
async def test_processes_events_and_wakes_cases_in_one_transaction() -> None:
    events = (make_event(), make_event())
    unit_of_work = MemoryMatchingUnitOfWork(events)
    service = ProcessMatchResolutionEvidenceChanges(unit_of_work)

    result = await service.execute(
        ProcessMatchResolutionEvidenceChangesCommand(limit=10, processed_at=NOW),
    )

    assert result.processed_event_count == 2
    assert result.woken_case_count == 4
    assert unit_of_work.entered is True
    assert unit_of_work.committed is True
    assert unit_of_work.match_resolution_evidence_changes.processed == [
        (event.event_id, NOW) for event in events
    ]
    assert unit_of_work.match_resolution_cases.wakeup_calls == [(event, NOW) for event in events]
    assert unit_of_work.match_resolution_evidence_changes.list_calls == [(10, NOW)]


@pytest.mark.asyncio
async def test_empty_outbox_commits_without_waking_any_case() -> None:
    unit_of_work = MemoryMatchingUnitOfWork(())
    service = ProcessMatchResolutionEvidenceChanges(unit_of_work)

    result = await service.execute(
        ProcessMatchResolutionEvidenceChangesCommand(processed_at=NOW),
    )

    assert result.processed_event_count == 0
    assert result.woken_case_count == 0
    assert unit_of_work.committed is True
    assert unit_of_work.match_resolution_cases.wakeup_calls == []


def test_processing_command_rejects_invalid_limits_and_naive_timestamps() -> None:
    with pytest.raises(ValueError, match="between 1 and 100"):
        ProcessMatchResolutionEvidenceChangesCommand(limit=0)
    with pytest.raises(ValueError, match="timezone-aware"):
        ProcessMatchResolutionEvidenceChangesCommand(
            processed_at=datetime(2026, 12, 25, 23, 30),
        )
