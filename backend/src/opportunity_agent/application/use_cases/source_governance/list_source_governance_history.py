"""Owner-authorized read access to one source's immutable decision history."""

from opportunity_agent.application.contracts.queries.list_source_governance_history import (
    ListSourceGovernanceHistoryQuery,
)
from opportunity_agent.application.contracts.results.source_governance_history_results import (
    ListSourceGovernanceHistoryResult,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.application.ports.security.source_governance_authorizer import (
    SourceGovernanceAuthorizer,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)


class ListSourceGovernanceHistory:
    """Read append-only source decisions after verifying project-owner permission."""

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def execute(
        self,
        query: ListSourceGovernanceHistoryQuery,
        *,
        actor: AuthenticatedActor,
    ) -> ListSourceGovernanceHistoryResult:
        """Require history permission before opening the registry transaction."""
        self._authorizer.require_permission(
            actor,
            SourceGovernancePermission.VIEW_SOURCE_REGISTRY_HISTORY,
        )
        async with self._unit_of_work as transaction:
            current = await transaction.source_authorizations.get_current(query.source_id)
            if current is None:
                raise ApplicationResourceNotFound(
                    "SourceAuthorization",
                    str(query.source_id),
                )
            revisions, total_count = await transaction.source_authorizations.list_versions(
                query.source_id,
                limit=query.limit,
                offset=query.offset,
            )
        return ListSourceGovernanceHistoryResult(
            source_id=query.source_id,
            revisions=revisions,
            total_count=total_count,
            limit=query.limit,
            offset=query.offset,
        )


__all__ = ["ListSourceGovernanceHistory"]
