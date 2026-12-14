"""Evaluate a source operation before routing it to a connector or processor."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands.evaluate_source_usage import (
    EvaluateSourceUsageCommand,
)
from opportunity_agent.application.contracts.results.source_usage_results import (
    EvaluateSourceUsageResult,
)
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    SourceUsagePolicy,
)


class EvaluateSourceUsage:
    """Apply the source's documented scope and current operational requirements."""

    def execute(self, command: EvaluateSourceUsageCommand) -> EvaluateSourceUsageResult:
        """Return an explicit allow/deny decision without performing external I/O."""
        decision = SourceUsagePolicy.evaluate(
            command.authorization,
            source_id=command.source_id,
            operational_status=command.operational_status,
            method=command.access_method,
            operation=command.operation,
            content_type=command.content_type,
            purpose=command.purpose,
            at=datetime.now(UTC),
        )
        return EvaluateSourceUsageResult(
            source_id=command.source_id,
            decision=decision,
        )
