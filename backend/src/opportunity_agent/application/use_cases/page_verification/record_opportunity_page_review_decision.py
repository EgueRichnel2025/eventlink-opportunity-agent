"""Authorize and persist one human review decision for an automated page observation."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands import (
    record_opportunity_page_review_decision,
)
from opportunity_agent.application.contracts.results.opportunity_page_verification_results import (
    RecordOpportunityPageReviewDecisionResult,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernanceTransitionDenied,
)
from opportunity_agent.application.ports.security.source_governance_authorizer import (
    SourceGovernanceAuthorizer,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageReviewDecision,
    PageInspectionStatus,
)


class RecordOpportunityPageReviewDecision:
    """Append owner-authorized human confirmation/rejection to an unconfirmed observation."""

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def execute(
        self,
        command: record_opportunity_page_review_decision.RecordOpportunityPageReviewDecisionCommand,
    ) -> RecordOpportunityPageReviewDecisionResult:
        """Require a verified project-owner actor and an eligible successful observation."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.REVIEW_OPPORTUNITY_PAGE,
        )
        async with self._unit_of_work as transaction:
            verification = await transaction.page_verifications.get_verification(
                command.verification_id
            )
            if verification is None:
                raise ApplicationResourceNotFound(
                    "OpportunityPageVerification",
                    str(command.verification_id),
                )
            if verification.status is not PageInspectionStatus.UNCONFIRMED:
                raise SourceGovernanceTransitionDenied(
                    "ONLY_SUCCESSFUL_UNCONFIRMED_PAGE_INSPECTIONS_CAN_BE_REVIEWED"
                )
            decision = OpportunityPageReviewDecision.create(
                verification_id=verification.verification_id,
                decision=command.decision,
                reviewer_reference=command.actor.audit_reference,
                rationale=command.rationale,
                decided_at=datetime.now(UTC),
            )
            await transaction.page_verifications.add_review_decision(decision)
            await transaction.commit()
        return RecordOpportunityPageReviewDecisionResult(decision=decision)
