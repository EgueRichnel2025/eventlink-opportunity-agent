"""List source items only when the source owner explicitly approved display."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.queries.list_source_items import (
    ListSourceItemsQuery,
)
from opportunity_agent.application.contracts.results.source_item_catalog_results import (
    ListSourceItemsResult,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    SourceUsagePolicy,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
    SourceOperation,
)


class ListSourceItems:
    """Read cached source publications without contacting the source provider."""

    def __init__(self, unit_of_work: CatalogUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(self, query: ListSourceItemsQuery) -> ListSourceItemsResult:
        """Require REDISTRIBUTE_CONTENT before returning publication data to a client."""
        async with self._unit_of_work as transaction:
            revision = await transaction.source_authorizations.get_current(query.source_id)
            operational = await transaction.source_operational_states.get_current(query.source_id)
            decision = SourceUsagePolicy.evaluate(
                revision.authorization if revision is not None else None,
                source_id=query.source_id,
                operational_status=operational.status if operational is not None else None,
                method=SourceAccessMethod.OFFICIAL_API,
                operation=SourceOperation.REDISTRIBUTE_CONTENT,
                content_type="application/json",
                purpose="opportunity_discovery",
                at=datetime.now(UTC),
            )
            if not decision.allowed:
                assert decision.denial_reason is not None
                raise SourceUsageDenied(str(query.source_id), decision.denial_reason)

            rows = await transaction.source_items.list_current_by_source(
                query.source_id,
                limit=query.limit + 1,
                offset=query.offset,
                search=query.search,
            )

        has_more = len(rows) > query.limit
        return ListSourceItemsResult(
            items=rows[: query.limit],
            limit=query.limit,
            offset=query.offset,
            has_more=has_more,
        )


__all__ = ["ListSourceItems"]
