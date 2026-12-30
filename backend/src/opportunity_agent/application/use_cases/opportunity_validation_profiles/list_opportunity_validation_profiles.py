"""Owner-authorized read access to current validation-profile registry entries."""

from opportunity_agent.application.contracts.queries.list_opportunity_validation_profiles import (
    ListOpportunityValidationProfilesQuery,
)
from opportunity_agent.application.contracts.results.opportunity_validation_profile_results import (
    ListOpportunityValidationProfilesResult,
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
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)


class ListOpportunityValidationProfiles:
    """Read only current profile revisions; history is exposed separately."""

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def execute(
        self,
        query: ListOpportunityValidationProfilesQuery,
        *,
        actor: AuthenticatedActor,
    ) -> ListOpportunityValidationProfilesResult:
        """Require owner access before opening the profile registry transaction."""
        self._authorizer.require_permission(
            actor,
            SourceGovernancePermission.VIEW_OPPORTUNITY_VALIDATION_PROFILES,
        )
        async with self._unit_of_work as transaction:
            (
                profiles,
                total_count,
            ) = await transaction.opportunity_validation_profiles.list_current_page(
                category=query.category,
                context_key=query.context_key,
                status=query.status,
                limit=query.limit,
                offset=query.offset,
            )
        return ListOpportunityValidationProfilesResult(
            profiles=profiles,
            total_count=total_count,
            limit=query.limit,
            offset=query.offset,
        )


__all__ = ["ListOpportunityValidationProfiles"]
