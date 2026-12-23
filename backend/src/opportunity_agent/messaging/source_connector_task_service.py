"""Compose governed source connector workflows for background task execution."""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.application.contracts.commands.check_source_connector_health import (
    CheckSourceConnectorHealthCommand,
)
from opportunity_agent.application.contracts.commands.discover_source_items import (
    DiscoverSourceItemsCommand,
)
from opportunity_agent.application.contracts.results.source_connector_results import (
    CheckSourceConnectorHealthResult,
    DiscoverSourceItemsResult,
)
from opportunity_agent.application.ports.connectors.source_connector_registry import (
    SourceConnectorRegistry,
)
from opportunity_agent.application.use_cases.source_connectors import (
    CheckSourceConnectorHealth,
    DiscoverSourceItems,
)
from opportunity_agent.application.use_cases.source_governance import (
    EvaluateSourceUsage,
    RecordSourceOperationalStatus,
)
from opportunity_agent.application.use_cases.source_item_ingestion import (
    PersistNormalizedSourceItem,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.persistence.transactions.catalog_unit_of_work import (
    SqlAlchemyCatalogUnitOfWork,
)


class SourceConnectorTaskService:
    """Build one short-lived application workflow per queued source task."""

    def __init__(
        self,
        registry: SourceConnectorRegistry,
        session_factory: async_sessionmaker[AsyncSession],
    ) -> None:
        self._registry = registry
        self._session_factory = session_factory

    def _unit_of_work(self) -> SqlAlchemyCatalogUnitOfWork:
        return SqlAlchemyCatalogUnitOfWork(self._session_factory)

    async def check_health(self, source_id: EntityId) -> CheckSourceConnectorHealthResult:
        """Run a governance-preflighted health probe for one configured source."""
        unit_of_work = self._unit_of_work()
        workflow = CheckSourceConnectorHealth(
            self._registry,
            EvaluateSourceUsage(unit_of_work),
            RecordSourceOperationalStatus(unit_of_work),
        )
        return await workflow.execute(CheckSourceConnectorHealthCommand(source_id))

    async def discover(
        self,
        *,
        source_id: EntityId,
        purpose: str,
        job_id: EntityId,
        limit: int,
        keyword: str | None = None,
    ) -> DiscoverSourceItemsResult:
        """Run bounded discovery and revalidate STORE_CONTENT for every publication."""
        unit_of_work = self._unit_of_work()
        workflow = DiscoverSourceItems(
            self._registry,
            EvaluateSourceUsage(unit_of_work),
            RecordSourceOperationalStatus(unit_of_work),
            PersistNormalizedSourceItem(unit_of_work),
        )
        return await workflow.execute(
            DiscoverSourceItemsCommand(
                source_id=source_id,
                purpose=purpose,
                job_id=job_id,
                limit=limit,
                keyword=keyword,
            )
        )


__all__ = ["SourceConnectorTaskService"]
