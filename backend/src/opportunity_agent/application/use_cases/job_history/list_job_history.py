"""Owner-authorized read access to the paginated operational job registry."""

from collections.abc import Callable

from opportunity_agent.application.contracts.queries.list_job_history import ListJobHistoryQuery
from opportunity_agent.application.contracts.results.job_history import ListJobHistoryResult
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.ports.security.source_governance_authorizer import (
    SourceGovernanceAuthorizer,
)
from opportunity_agent.application.ports.transactions.job_history_unit_of_work import (
    JobHistoryUnitOfWork,
)


class ListJobHistory:
    """List operational jobs after verifying the dedicated owner permission."""

    def __init__(
        self,
        unit_of_work_factory: Callable[[], JobHistoryUnitOfWork],
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._authorizer = authorizer

    async def execute(
        self,
        query: ListJobHistoryQuery,
        *,
        actor: AuthenticatedActor,
    ) -> ListJobHistoryResult:
        """Authorize before opening PostgreSQL and return a bounded newest-first page."""
        self._authorizer.require_permission(actor, SourceGovernancePermission.VIEW_JOB_HISTORY)
        async with self._unit_of_work_factory() as transaction:
            jobs, total_count = await transaction.job_history.list_runs(
                limit=query.limit,
                offset=query.offset,
                status=query.status,
                job_type=query.job_type,
            )
        return ListJobHistoryResult(
            jobs=jobs,
            total_count=total_count,
            limit=query.limit,
            offset=query.offset,
        )


__all__ = ["ListJobHistory"]
