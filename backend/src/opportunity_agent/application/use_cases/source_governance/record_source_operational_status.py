"""Persist a trusted source-health observation with optimistic concurrency control."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands.record_source_operational_status import (
    RecordSourceOperationalStatusCommand,
)
from opportunity_agent.application.contracts.results.source_operational_status_results import (
    RecordSourceOperationalStatusResult,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import CatalogUnitOfWork
from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
)


class RecordSourceOperationalStatus:
    """Record the latest connector state without changing governance authorization.

    This use case is an internal application boundary. It is deliberately not exposed
    as a public HTTP route; future connector/health-monitor adapters must authenticate
    their reporter before calling it.
    """

    def __init__(self, unit_of_work: CatalogUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self, command: RecordSourceOperationalStatusCommand
    ) -> RecordSourceOperationalStatusResult:
        """Create or replace the latest operational snapshot in a short transaction."""
        async with self._unit_of_work as transaction:
            current = await transaction.source_operational_states.get_current(command.source_id)
            state = SourceOperationalState(
                source_id=command.source_id,
                status=command.operational_status,
                version=1 if current is None else current.version + 1,
                observed_at=datetime.now(UTC),
                observed_by=command.observed_by,
                change_reason=command.change_reason,
            )
            if current is None:
                await transaction.source_operational_states.add_initial(state)
            else:
                await transaction.source_operational_states.update(
                    state, expected_previous_version=current.version
                )
            await transaction.commit()
        return RecordSourceOperationalStatusResult(state=state)
