"""Preflight, discover, and persist publications from one configured source connector."""

from opportunity_agent.application.contracts.commands.discover_source_items import (
    DiscoverSourceItemsCommand,
)
from opportunity_agent.application.contracts.commands.evaluate_source_usage import (
    EvaluateSourceUsageCommand,
)
from opportunity_agent.application.contracts.commands.persist_normalized_source_item import (
    PersistNormalizedSourceItemCommand,
)
from opportunity_agent.application.contracts.commands.record_source_operational_status import (
    RecordSourceOperationalStatusCommand,
)
from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.application.contracts.results.source_connector_results import (
    DiscoverSourceItemsResult,
)
from opportunity_agent.application.contracts.results.source_item_ingestion_results import (
    PersistNormalizedSourceItemResult,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.application.ports.connectors.source_connector_registry import (
    SourceConnectorRegistry,
)
from opportunity_agent.application.use_cases.source_governance import (
    EvaluateSourceUsage,
    RecordSourceOperationalStatus,
)
from opportunity_agent.application.use_cases.source_item_ingestion import (
    PersistNormalizedSourceItem,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceOperation,
)


class DiscoverSourceItems:
    """Run a connector only after current governance and operational state allow it."""

    def __init__(
        self,
        connector_registry: SourceConnectorRegistry,
        evaluate_source_usage: EvaluateSourceUsage,
        record_operational_status: RecordSourceOperationalStatus,
        persist_normalized_source_item: PersistNormalizedSourceItem,
    ) -> None:
        self._connector_registry = connector_registry
        self._evaluate_source_usage = evaluate_source_usage
        self._record_operational_status = record_operational_status
        self._persist_normalized_source_item = persist_normalized_source_item

    async def execute(self, command: DiscoverSourceItemsCommand) -> DiscoverSourceItemsResult:
        """Preflight DISCOVER, fetch once, then recheck STORE_CONTENT per publication."""
        connector = self._connector_registry.get(command.source_id)

        decision = await self._evaluate_source_usage.execute(
            EvaluateSourceUsageCommand(
                source_id=command.source_id,
                access_method=connector.access_method,
                operation=SourceOperation.DISCOVER,
                content_type=connector.content_type,
                purpose=command.purpose,
            )
        )
        if not decision.decision.allowed:
            assert decision.decision.denial_reason is not None
            raise SourceUsageDenied(
                str(command.source_id),
                decision.decision.denial_reason,
                decision.decision.operational_status,
            )

        for operation in connector.discovery_required_operations:
            detail_decision = await self._evaluate_source_usage.execute(
                EvaluateSourceUsageCommand(
                    source_id=command.source_id,
                    access_method=connector.access_method,
                    operation=operation,
                    content_type=connector.content_type,
                    purpose=command.purpose,
                )
            )
            if not detail_decision.decision.allowed:
                assert detail_decision.decision.denial_reason is not None
                raise SourceUsageDenied(
                    str(command.source_id),
                    detail_decision.decision.denial_reason,
                    detail_decision.decision.operational_status,
                )

        try:
            discovery = await connector.discover(
                ConnectorDiscoveryRequest(
                    query_id=command.query_id,
                    job_id=command.job_id,
                    limit=command.limit,
                    keyword=command.keyword,
                    start_record_num=command.start_record_num,
                    previous_page_fingerprint=command.previous_page_fingerprint,
                    cursor_token=command.cursor_token,
                    cursor_scope_id=command.cursor_scope_id,
                )
            )
        except SourceConnectorFailure as error:
            await self._record_operational_status.execute(
                RecordSourceOperationalStatusCommand(
                    source_id=command.source_id,
                    operational_status=error.operational_status,
                    observed_by=connector.connector_id,
                    change_reason=f"Connector discovery failed ({error.code}).",
                )
            )
            raise

        if discovery.source_id != command.source_id:
            raise InvariantViolation(
                "CONNECTOR_SOURCE_MISMATCH",
                "Connector returned publications for another registered source.",
            )
        if discovery.content_type != connector.content_type:
            raise InvariantViolation(
                "CONNECTOR_CONTENT_TYPE_MISMATCH",
                "Connector returned a feed type different from its preflight contract.",
            )
        for item in discovery.items:
            if (
                item.identity.source_id != command.source_id
                or item.provenance.source_id != command.source_id
                or item.provenance.connector_id != connector.connector_id
            ):
                raise InvariantViolation(
                    "CONNECTOR_PROVENANCE_MISMATCH",
                    "Connector publication identity or provenance belongs to a different source.",
                )

        await self._record_operational_status.execute(
            RecordSourceOperationalStatusCommand(
                source_id=command.source_id,
                operational_status=OperationalStatus.ENABLED,
                observed_by=connector.connector_id,
                change_reason="The feed endpoint returned a valid discovery response.",
            )
        )

        persisted: list[PersistNormalizedSourceItemResult] = []
        for item in discovery.items:
            persisted.append(
                await self._persist_normalized_source_item.execute(
                    PersistNormalizedSourceItemCommand(
                        source_item=item,
                        access_method=connector.access_method,
                        purpose=command.purpose,
                    )
                )
            )
        return DiscoverSourceItemsResult(discovery=discovery, persisted_items=tuple(persisted))
