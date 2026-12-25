"""Owner-authorized read access to the current source governance registry."""

from opportunity_agent.application.contracts.queries.list_source_governance import (
    ListSourceGovernanceQuery,
)
from opportunity_agent.application.contracts.results.source_governance_list_results import (
    CurrentSourceRegistryItem,
    ListSourceGovernanceResult,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.ports.security.source_governance_authorizer import (
    SourceGovernanceAuthorizer,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)


class ListSourceGovernance:
    """Read only the latest decision for each source, never its revision history."""

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def execute(
        self,
        query: ListSourceGovernanceQuery,
        *,
        actor: AuthenticatedActor,
    ) -> ListSourceGovernanceResult:
        """Require project-owner access before opening the registry transaction."""
        self._authorizer.require_permission(
            actor,
            SourceGovernancePermission.VIEW_SOURCE_REGISTRY,
        )
        async with self._unit_of_work as transaction:
            authorizations, total_count = await transaction.source_authorizations.list_current_page(
                status=query.status,
                limit=query.limit,
                offset=query.offset,
                search=query.search,
                review_due_before=query.review_due_before,
                operational_status=query.operational_status,
                operational_observed_before=query.operational_observed_before,
            )
            operational_states = await transaction.source_operational_states.get_current_many(
                tuple(item.authorization.source_id for item in authorizations)
            )
        states_by_source = {state.source_id: state for state in operational_states}
        sources = tuple(
            CurrentSourceRegistryItem(
                authorization=authorization,
                operational_state=states_by_source.get(authorization.authorization.source_id),
            )
            for authorization in authorizations
        )
        return ListSourceGovernanceResult(
            sources=sources,
            total_count=total_count,
            limit=query.limit,
            offset=query.offset,
        )


__all__ = ["ListSourceGovernance"]
