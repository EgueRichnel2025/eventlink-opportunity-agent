"""Consume assertion-change outbox events and wake exactly affected resolution cases."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands import (
    ProcessMatchResolutionEvidenceChangesCommand,
)
from opportunity_agent.application.contracts.results import (
    ProcessMatchResolutionEvidenceChangesResult,
)
from opportunity_agent.application.ports.transactions.matching_unit_of_work import (
    MatchingUnitOfWork,
)


class ProcessMatchResolutionEvidenceChanges:
    """Atomically wake waiting cases and acknowledge their durable evidence events."""

    def __init__(self, unit_of_work: MatchingUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: ProcessMatchResolutionEvidenceChangesCommand,
    ) -> ProcessMatchResolutionEvidenceChangesResult:
        """Process only events that occurred by this run's timestamp, under row locks."""
        at = command.processed_at or datetime.now(UTC)
        processed_count = 0
        woken_count = 0
        async with self._unit_of_work as transaction:
            events = await transaction.match_resolution_evidence_changes.list_pending(
                limit=command.limit,
                occurred_before=at,
            )
            for event in events:
                woken_count += await transaction.match_resolution_cases.wake_for_evidence_change(
                    event,
                    at=at,
                )
                await transaction.match_resolution_evidence_changes.mark_processed(
                    event.event_id,
                    at=at,
                )
                processed_count += 1
            await transaction.commit()
        return ProcessMatchResolutionEvidenceChangesResult(
            processed_event_count=processed_count,
            woken_case_count=woken_count,
        )


__all__ = ["ProcessMatchResolutionEvidenceChanges"]
