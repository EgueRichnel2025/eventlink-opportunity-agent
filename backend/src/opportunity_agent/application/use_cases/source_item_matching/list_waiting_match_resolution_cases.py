"""Read the bounded unresolved identity queue for the configured project owner."""

from opportunity_agent.application.contracts.queries.list_waiting_match_resolution_cases import (
    ListWaitingMatchResolutionCasesQuery,
)
from opportunity_agent.application.contracts.results.waiting_match_resolution_case_results import (
    ListWaitingMatchResolutionCasesResult,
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
from opportunity_agent.application.ports.transactions.matching_unit_of_work import (
    MatchingUnitOfWork,
)


class ListWaitingMatchResolutionCases:
    """Return unresolved cases after checking the explicit owner permission."""

    def __init__(
        self,
        unit_of_work: MatchingUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def execute(
        self,
        query: ListWaitingMatchResolutionCasesQuery,
        *,
        actor: AuthenticatedActor,
    ) -> ListWaitingMatchResolutionCasesResult:
        """Authorize before opening a database transaction, then perform read-only queries."""
        self._authorizer.require_permission(
            actor,
            SourceGovernancePermission.VIEW_MATCH_RESOLUTION_CASES,
        )
        async with self._unit_of_work as transaction:
            cases = await transaction.match_resolution_cases.list_waiting_for_evidence(
                limit=query.limit,
                offset=query.offset,
            )
            total_count = await transaction.match_resolution_cases.count_waiting_for_evidence()
        return ListWaitingMatchResolutionCasesResult(
            cases=cases,
            total_count=total_count,
            limit=query.limit,
            offset=query.offset,
        )


__all__ = ["ListWaitingMatchResolutionCases"]
