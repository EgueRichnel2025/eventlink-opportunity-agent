"""List source items only when each contributing source explicitly permits display."""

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
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    SourceUsagePolicy,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
    SourceOperation,
)


class ListSourceItems:
    """Read cached publications across sources without contacting source providers."""

    def __init__(self, unit_of_work: CatalogUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(self, query: ListSourceItemsQuery) -> ListSourceItemsResult:
        """Filter sources by their own REDISTRIBUTE_CONTENT authorization before reading."""
        authorized_source_ids: list[EntityId] = []
        first_denial: SourceUsageDenied | None = None
        now = datetime.now(UTC)

        async with self._unit_of_work as transaction:
            for source_id in query.source_ids:
                revision = await transaction.source_authorizations.get_current(source_id)
                operational = await transaction.source_operational_states.get_current(source_id)
                decision = SourceUsagePolicy.evaluate(
                    revision.authorization if revision is not None else None,
                    source_id=source_id,
                    operational_status=(operational.status if operational is not None else None),
                    method=SourceAccessMethod.OFFICIAL_API,
                    operation=SourceOperation.REDISTRIBUTE_CONTENT,
                    content_type="application/json",
                    purpose="opportunity_discovery",
                    at=now,
                )
                if decision.allowed:
                    authorized_source_ids.append(source_id)
                elif first_denial is None:
                    assert decision.denial_reason is not None
                    first_denial = SourceUsageDenied(
                        str(source_id),
                        decision.denial_reason,
                        decision.operational_status,
                    )

            if not authorized_source_ids:
                if first_denial is not None:
                    raise first_denial
                raise ValueError("No catalog source is configured for display.")

            rows = await transaction.source_items.list_current_by_sources(
                tuple(authorized_source_ids),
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
