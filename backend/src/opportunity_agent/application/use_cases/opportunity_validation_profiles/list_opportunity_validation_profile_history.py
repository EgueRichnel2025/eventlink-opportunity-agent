"""Owner-authorized read access to immutable validation-profile lifecycle history."""

from opportunity_agent.application.contracts.queries.list_opportunity_validation_profile_history import (  # noqa: E501
    ListOpportunityValidationProfileHistoryQuery,
)
from opportunity_agent.application.contracts.results.opportunity_validation_profile_results import (
    ListOpportunityValidationProfileHistoryResult,
)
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
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)


class ListOpportunityValidationProfileHistory:
    """Read append-only profile revisions after verifying project-owner permission."""

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def execute(
        self,
        query: ListOpportunityValidationProfileHistoryQuery,
        *,
        actor: AuthenticatedActor,
    ) -> ListOpportunityValidationProfileHistoryResult:
        """Require history permission before opening the profile registry transaction."""
        self._authorizer.require_permission(
            actor,
            SourceGovernancePermission.VIEW_OPPORTUNITY_VALIDATION_PROFILES,
        )
        async with self._unit_of_work as transaction:
            current = await transaction.opportunity_validation_profiles.get_current(
                query.profile_id
            )
            if current is None:
                raise ApplicationResourceNotFound(
                    "OpportunityValidationProfile",
                    str(query.profile_id),
                )
            (
                revisions,
                total_count,
            ) = await transaction.opportunity_validation_profiles.list_versions(
                query.profile_id,
                limit=query.limit,
                offset=query.offset,
            )
        return ListOpportunityValidationProfileHistoryResult(
            profile_id=query.profile_id,
            revisions=revisions,
            total_count=total_count,
            limit=query.limit,
            offset=query.offset,
        )


__all__ = ["ListOpportunityValidationProfileHistory"]
