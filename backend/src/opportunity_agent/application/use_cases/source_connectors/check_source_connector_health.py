"""Preflight and execute one explicitly authorized connector health request."""

from opportunity_agent.application.contracts.commands.check_source_connector_health import (
    CheckSourceConnectorHealthCommand,
)
from opportunity_agent.application.contracts.commands.evaluate_source_usage import (
    EvaluateSourceUsageCommand,
)
from opportunity_agent.application.contracts.commands.record_source_operational_status import (
    RecordSourceOperationalStatusCommand,
)
from opportunity_agent.application.contracts.results.source_connector_results import (
    CheckSourceConnectorHealthResult,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.application.ports.connectors.source_connector import SourceConnector
from opportunity_agent.application.use_cases.source_governance import (
    EvaluateSourceUsage,
    RecordSourceOperationalStatus,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceOperation,
)


class CheckSourceConnectorHealth:
    """Allow health checks without an existing ENABLED state, but never without approval."""

    def __init__(
        self,
        connector: SourceConnector,
        evaluate_source_usage: EvaluateSourceUsage,
        record_operational_status: RecordSourceOperationalStatus,
    ) -> None:
        self._connector = connector
        self._evaluate_source_usage = evaluate_source_usage
        self._record_operational_status = record_operational_status

    async def execute(
        self, command: CheckSourceConnectorHealthCommand
    ) -> CheckSourceConnectorHealthResult:
        """Authorize CHECK_HEALTH before transport, then persist the observed result."""
        if command.source_id != self._connector.source_id:
            raise ValueError("Health-check source does not match the configured connector.")

        decision = await self._evaluate_source_usage.execute(
            EvaluateSourceUsageCommand(
                source_id=command.source_id,
                access_method=self._connector.access_method,
                operation=SourceOperation.CHECK_HEALTH,
                content_type=self._connector.content_type,
                purpose=command.purpose,
            )
        )
        if not decision.decision.allowed:
            assert decision.decision.denial_reason is not None
            raise SourceUsageDenied(str(command.source_id), decision.decision.denial_reason)

        try:
            health = await self._connector.check_health()
        except SourceConnectorFailure as error:
            await self._record_operational_status.execute(
                RecordSourceOperationalStatusCommand(
                    source_id=command.source_id,
                    operational_status=error.operational_status,
                    observed_by=self._connector.connector_id,
                    change_reason=f"Connector health check failed ({error.code}).",
                )
            )
            raise

        await self._record_operational_status.execute(
            RecordSourceOperationalStatusCommand(
                source_id=command.source_id,
                operational_status=OperationalStatus.ENABLED,
                observed_by=self._connector.connector_id,
                change_reason="The configured feed endpoint returned a valid feed document.",
            )
        )
        return CheckSourceConnectorHealthResult(health=health)
