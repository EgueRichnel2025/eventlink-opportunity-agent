"""Owner-authorized read access to a job and its ordered execution events."""

from collections.abc import Callable

from opportunity_agent.application.contracts.queries.get_job_history import GetJobHistoryQuery
from opportunity_agent.application.contracts.results.job_history import GetJobHistoryResult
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
from opportunity_agent.application.ports.transactions.job_history_unit_of_work import (
    JobHistoryUnitOfWork,
)


class GetJobHistory:
    """Read one job projection and event timeline after owner authorization."""

    def __init__(
        self,
        unit_of_work_factory: Callable[[], JobHistoryUnitOfWork],
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._authorizer = authorizer

    async def execute(
        self,
        query: GetJobHistoryQuery,
        *,
        actor: AuthenticatedActor,
    ) -> GetJobHistoryResult:
        """Authorize before opening PostgreSQL and return only this job's events."""
        self._authorizer.require_permission(actor, SourceGovernancePermission.VIEW_JOB_HISTORY)
        async with self._unit_of_work_factory() as transaction:
            run = await transaction.job_history.get_run(query.job_id)
            if run is None:
                raise ApplicationResourceNotFound("JobRun", str(query.job_id))
            events = await transaction.job_history.list_events(
                query.job_id,
                limit=query.event_limit,
                offset=query.event_offset,
            )
        return GetJobHistoryResult(
            job=run,
            events=events,
            event_limit=query.event_limit,
            event_offset=query.event_offset,
        )


__all__ = ["GetJobHistory"]
