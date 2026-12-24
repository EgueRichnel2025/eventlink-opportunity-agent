"""Persist one automated page-inspection outcome without human certification."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands.record_opportunity_page_verification import (
    RecordOpportunityPageVerificationCommand,
)
from opportunity_agent.application.contracts.results.opportunity_page_verification_results import (
    RecordOpportunityPageVerificationResult,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageVerification,
)


class RecordOpportunityPageVerification:
    """Append an inspection status and its exact evidence references to the catalog."""

    def __init__(self, unit_of_work: CatalogUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: RecordOpportunityPageVerificationCommand,
    ) -> RecordOpportunityPageVerificationResult:
        """Persist the result with a server-generated UTC timestamp."""
        verification = OpportunityPageVerification.create(
            opportunity_id=command.opportunity_id,
            opportunity_version=command.opportunity_version,
            requested_url=command.requested_url,
            destination_host=command.destination_host,
            operator_source_id=command.operator_source_id,
            page_source_item_id=command.page_source_item_id,
            page_source_item_version=command.page_source_item_version,
            status=command.status,
            status_reason=command.status_reason,
            observed_at=datetime.now(UTC),
        )
        async with self._unit_of_work as transaction:
            await transaction.page_verifications.add_verification(verification)
            await transaction.commit()
        return RecordOpportunityPageVerificationResult(verification=verification)
