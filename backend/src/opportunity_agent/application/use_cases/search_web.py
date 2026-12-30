"""Governed Web search returning transient leads without persisting provider output."""

from opportunity_agent.application.contracts.commands.evaluate_source_usage import (
    EvaluateSourceUsageCommand,
)
from opportunity_agent.application.contracts.commands.record_source_operational_status import (
    RecordSourceOperationalStatusCommand,
)
from opportunity_agent.application.contracts.results.source_usage_results import (
    EvaluateSourceUsageResult,
)
from opportunity_agent.application.contracts.web_search import (
    WebSearchRequest,
    WebSearchResponse,
)
from opportunity_agent.application.errors import (
    SourceUsageDenied,
    WebSearchProviderFailure,
)
from opportunity_agent.application.ports.web_search_provider_registry import (
    WebSearchProviderRegistry,
)
from opportunity_agent.application.use_cases.source_governance import (
    EvaluateSourceUsage,
    RecordSourceOperationalStatus,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceOperation,
)


class SearchWeb:
    """Execute only providers whose current source decision allows discovery.

    This use case intentionally does not write search results to SourceItems or the
    canonical opportunity catalogue. A provider must receive a separate STORE_CONTENT
    approval and a dedicated ingestion workflow before any result can be retained.
    """

    def __init__(
        self,
        *,
        provider_registry: WebSearchProviderRegistry,
        evaluate_source_usage: EvaluateSourceUsage,
        record_operational_status: RecordSourceOperationalStatus,
    ) -> None:
        self._provider_registry = provider_registry
        self._evaluate_source_usage = evaluate_source_usage
        self._record_operational_status = record_operational_status

    async def execute(
        self,
        *,
        source_id: EntityId,
        request: WebSearchRequest,
        purpose: str = "opportunity_discovery",
    ) -> WebSearchResponse:
        """Preflight exact discovery permission, query once, and record health only."""
        provider = self._provider_registry.get(source_id)
        decision: EvaluateSourceUsageResult = await self._evaluate_source_usage.execute(
            EvaluateSourceUsageCommand(
                source_id=source_id,
                access_method=provider.access_method,
                operation=SourceOperation.DISCOVER,
                content_type=provider.content_type,
                purpose=purpose,
                # A first successful discovery doubles as the minimum health probe.
                # The policy permits this only while health is unknown/degraded.
                is_health_probe=True,
            )
        )
        if not decision.decision.allowed:
            assert decision.decision.denial_reason is not None
            raise SourceUsageDenied(
                str(source_id),
                decision.decision.denial_reason,
                decision.decision.operational_status,
            )

        try:
            result = await provider.search(request)
        except WebSearchProviderFailure as error:
            await self._record_operational_status.execute(
                RecordSourceOperationalStatusCommand(
                    source_id=source_id,
                    operational_status=error.operational_status,
                    observed_by=provider.provider_id,
                    change_reason=f"Web search request failed ({error.code}).",
                )
            )
            raise

        if result.source_id != source_id or result.provider_id != provider.provider_id:
            raise ValueError("Web search provider returned mismatched source provenance.")

        await self._record_operational_status.execute(
            RecordSourceOperationalStatusCommand(
                source_id=source_id,
                operational_status=OperationalStatus.ENABLED,
                observed_by=provider.provider_id,
                change_reason="The Web search provider returned a valid search response.",
            )
        )
        return result


__all__ = ["SearchWeb"]
