"""List bounded page-inspection history behind the project-owner permission check."""

from opportunity_agent.application.contracts.commands.list_opportunity_page_verifications import (
    ListOpportunityPageVerificationsCommand,
)
from opportunity_agent.application.contracts.results import (
    list_opportunity_page_verifications_results,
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


class ListOpportunityPageVerifications:
    """Read the audit trail without allowing unauthenticated opportunity enumeration."""

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def execute(
        self,
        command: ListOpportunityPageVerificationsCommand,
    ) -> list_opportunity_page_verifications_results.ListOpportunityPageVerificationsResult:
        """Authorize the actor, then return a bounded, newest-first inspection history."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.VIEW_OPPORTUNITY_PAGE_VERIFICATIONS,
        )
        async with self._unit_of_work as transaction:
            verifications = await transaction.page_verifications.list_for_opportunity(
                command.opportunity_id,
                limit=command.limit,
                offset=command.offset,
            )
            items_list: list[
                list_opportunity_page_verifications_results.OpportunityPageVerificationHistoryItem
            ] = []
            for verification in verifications:
                latest_decision = await transaction.page_verifications.get_latest_review_decision(
                    verification.verification_id
                )
                items_list.append(
                    list_opportunity_page_verifications_results.OpportunityPageVerificationHistoryItem(
                        verification=verification,
                        latest_review_decision=latest_decision,
                    )
                )
            items = tuple(items_list)
            await transaction.commit()
        return list_opportunity_page_verifications_results.ListOpportunityPageVerificationsResult(
            items=items
        )
