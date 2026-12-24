"""Owner-authorized facade for reading and reviewing page-inspection history."""

from opportunity_agent.application.contracts.commands import (
    record_opportunity_page_review_decision,
)
from opportunity_agent.application.contracts.commands.list_opportunity_page_verifications import (
    ListOpportunityPageVerificationsCommand,
)
from opportunity_agent.application.contracts.results import (
    ListOpportunityPageVerificationsResult,
    RecordOpportunityPageReviewDecisionResult,
)
from opportunity_agent.application.ports.security.source_governance_authorizer import (
    SourceGovernanceAuthorizer,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)

from .list_opportunity_page_verifications import ListOpportunityPageVerifications
from .record_opportunity_page_review_decision import RecordOpportunityPageReviewDecision


class ManageOpportunityPageVerifications:
    """Expose page-history queries and owner-only human decisions behind one boundary."""

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._list = ListOpportunityPageVerifications(unit_of_work, authorizer)
        self._review = RecordOpportunityPageReviewDecision(unit_of_work, authorizer)

    async def list_for_opportunity(
        self,
        command: ListOpportunityPageVerificationsCommand,
    ) -> ListOpportunityPageVerificationsResult:
        """Return the opportunity's bounded inspection and review history."""
        return await self._list.execute(command)

    async def record_review_decision(
        self,
        command: record_opportunity_page_review_decision.RecordOpportunityPageReviewDecisionCommand,
    ) -> RecordOpportunityPageReviewDecisionResult:
        """Append a verified owner's human review decision."""
        return await self._review.execute(command)
