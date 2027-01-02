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
from opportunity_agent.domain.source_items.entities.source_item import SourceItem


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
                authorization = revision.authorization if revision is not None else None
                approved_uses = (
                    tuple(
                        use
                        for use in authorization.approved_scope.uses
                        if use.operation is SourceOperation.REDISTRIBUTE_CONTENT
                        and use.purpose == "opportunity_discovery"
                    )
                    if authorization is not None and authorization.approved_scope is not None
                    else ()
                )
                source_decisions = tuple(
                    SourceUsagePolicy.evaluate(
                        authorization,
                        source_id=source_id,
                        operational_status=(
                            operational.status if operational is not None else None
                        ),
                        method=use.access_method,
                        operation=SourceOperation.REDISTRIBUTE_CONTENT,
                        content_type=use.content_type,
                        purpose=use.purpose,
                        at=now,
                    )
                    for use in approved_uses
                )
                allowed = any(decision.allowed for decision in source_decisions)
                if allowed:
                    authorized_source_ids.append(source_id)
                elif first_denial is None:
                    scope_uses = (
                        tuple(authorization.approved_scope.uses)
                        if authorization is not None and authorization.approved_scope is not None
                        else ()
                    )
                    reference_use = (
                        approved_uses[0]
                        if approved_uses
                        else (scope_uses[0] if scope_uses else None)
                    )
                    decision = SourceUsagePolicy.evaluate(
                        authorization,
                        source_id=source_id,
                        operational_status=(
                            operational.status if operational is not None else None
                        ),
                        method=(
                            reference_use.access_method
                            if reference_use is not None
                            else SourceAccessMethod.PUBLIC_FEED
                        ),
                        operation=SourceOperation.REDISTRIBUTE_CONTENT,
                        content_type=(
                            reference_use.content_type
                            if reference_use is not None
                            else "application/rss+xml"
                        ),
                        purpose="opportunity_discovery",
                        at=now,
                    )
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

    async def get_current(
        self,
        *,
        source_ids: tuple[EntityId, ...],
        source_item_id: EntityId,
    ) -> SourceItem | None:
        """Return one exact current item only when its own source remains approved for display."""
        if not source_ids:
            raise ValueError("At least one catalog source ID is required.")
        now = datetime.now(UTC)
        async with self._unit_of_work as transaction:
            item = await transaction.source_items.get_current(source_item_id)
            if item is None or item.identity.source_id not in source_ids:
                return None
            source_id = item.identity.source_id
            revision = await transaction.source_authorizations.get_current(source_id)
            operational = await transaction.source_operational_states.get_current(source_id)
            authorization = revision.authorization if revision is not None else None
            approved_uses = (
                tuple(
                    use
                    for use in authorization.approved_scope.uses
                    if use.operation is SourceOperation.REDISTRIBUTE_CONTENT
                    and use.purpose == "opportunity_discovery"
                )
                if authorization is not None and authorization.approved_scope is not None
                else ()
            )
            allowed = any(
                SourceUsagePolicy.evaluate(
                    authorization,
                    source_id=source_id,
                    operational_status=operational.status if operational is not None else None,
                    method=use.access_method,
                    operation=SourceOperation.REDISTRIBUTE_CONTENT,
                    content_type=use.content_type,
                    purpose=use.purpose,
                    at=now,
                ).allowed
                for use in approved_uses
            )
            if not allowed:
                raise SourceUsageDenied(str(source_id), "SOURCE_NOT_APPROVED_FOR_DISPLAY")
            return item


__all__ = ["ListSourceItems"]
