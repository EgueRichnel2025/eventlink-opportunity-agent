"""Read the bounded open identity queue for the configured project owner."""

from opportunity_agent.application.contracts.queries.list_open_match_resolution_cases import (
    ListOpenMatchResolutionCasesQuery,
)
from opportunity_agent.application.contracts.results.open_match_resolution_case_results import (
    ListOpenMatchResolutionCasesResult,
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


class ListOpenMatchResolutionCases:
    """Return waiting and ready cases after checking the explicit owner permission."""

    def __init__(
        self,
        unit_of_work: MatchingUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def execute(
        self,
        query: ListOpenMatchResolutionCasesQuery,
        *,
        actor: AuthenticatedActor,
    ) -> ListOpenMatchResolutionCasesResult:
        """Authorize before querying; this read never acquires evidence or changes case state."""
        self._authorizer.require_permission(
            actor,
            SourceGovernancePermission.VIEW_MATCH_RESOLUTION_CASES,
        )
        async with self._unit_of_work as transaction:
            cases = await transaction.match_resolution_cases.list_open_for_review(
                limit=query.limit,
                offset=query.offset,
            )
            total_count = await transaction.match_resolution_cases.count_open_for_review()
        return ListOpenMatchResolutionCasesResult(
            cases=cases,
            total_count=total_count,
            limit=query.limit,
            offset=query.offset,
        )


__all__ = ["ListOpenMatchResolutionCases"]
