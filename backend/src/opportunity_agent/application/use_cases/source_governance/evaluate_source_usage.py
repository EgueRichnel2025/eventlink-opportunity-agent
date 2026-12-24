"""Evaluate a source operation before routing it to a connector or processor."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands.evaluate_source_usage import (
    EvaluateSourceUsageCommand,
)
from opportunity_agent.application.contracts.results.source_usage_results import (
    EvaluateSourceUsageResult,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    SourceUsagePolicy,
)


class EvaluateSourceUsage:
    """Apply the latest persisted source scope and operational requirements."""

    def __init__(self, unit_of_work: CatalogUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: EvaluateSourceUsageCommand,
    ) -> EvaluateSourceUsageResult:
        """Load the current governance decision and evaluate it before external I/O."""
        async with self._unit_of_work as transaction:
            revision = await transaction.source_authorizations.get_current(command.source_id)
            operational_state = await transaction.source_operational_states.get_current(
                command.source_id
            )
            decision = SourceUsagePolicy.evaluate(
                revision.authorization if revision is not None else None,
                source_id=command.source_id,
                operational_status=(
                    operational_state.status if operational_state is not None else None
                ),
                method=command.access_method,
                operation=command.operation,
                content_type=command.content_type,
                purpose=command.purpose,
                at=datetime.now(UTC),
                is_health_probe=command.is_health_probe,
                destination_host=command.destination_host,
            )
            await transaction.commit()
        return EvaluateSourceUsageResult(
            source_id=command.source_id,
            decision=decision,
        )
