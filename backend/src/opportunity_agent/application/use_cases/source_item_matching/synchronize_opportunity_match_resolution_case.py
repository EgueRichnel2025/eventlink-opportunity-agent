"""Keep the autonomous identity-resolution case aligned with matching evaluations."""

from opportunity_agent.application.contracts.commands.sync_match_resolution_case import (
    SynchronizeOpportunityMatchResolutionCaseCommand,
)
from opportunity_agent.application.contracts.results.match_resolution_case_results import (
    SynchronizeOpportunityMatchResolutionCaseResult,
)
from opportunity_agent.application.ports.transactions.matching_unit_of_work import (
    MatchingUnitOfWork,
)


class SynchronizeOpportunityMatchResolutionCase:
    """Open, refresh, resolve or supersede the case for one exact candidate pair."""

    def __init__(self, unit_of_work: MatchingUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: SynchronizeOpportunityMatchResolutionCaseCommand,
    ) -> SynchronizeOpportunityMatchResolutionCaseResult:
        evaluation = command.evaluation
        async with self._unit_of_work as transaction:
            case = await transaction.match_resolution_cases.synchronize(
                evaluation,
                occurred_at=command.occurred_at,
                closure_rationale=command.closure_rationale or evaluation.rationale,
            )
            await transaction.commit()
        return SynchronizeOpportunityMatchResolutionCaseResult(case=case)
