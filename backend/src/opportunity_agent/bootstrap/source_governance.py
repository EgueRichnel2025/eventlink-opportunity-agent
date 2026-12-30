"""Bootstrap the PostgreSQL-backed source governance administrative API."""

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.api.v1.admin import (
    match_resolution_cases_router,
    opportunity_page_verification_router,
    opportunity_validation_profiles_router,
    source_governance_router,
)
from opportunity_agent.application.use_cases.opportunity_validation_profiles import (
    ListOpportunityValidationProfileHistory,
    ListOpportunityValidationProfiles,
    ManageOpportunityValidationProfiles,
)
from opportunity_agent.application.use_cases.page_verification import (
    ManageOpportunityPageVerifications,
)
from opportunity_agent.application.use_cases.source_governance import (
    ListSourceGovernance,
    ListSourceGovernanceHistory,
    ManageSourceGovernance,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    GetMatchResolutionCaseDetail,
    ListOpenMatchResolutionCases,
    ListWaitingMatchResolutionCases,
)
from opportunity_agent.configuration import SourceGovernanceSettings
from opportunity_agent.persistence.transactions.catalog_unit_of_work import (
    SqlAlchemyCatalogUnitOfWork,
)
from opportunity_agent.persistence.transactions.matching_unit_of_work import (
    SqlAlchemyMatchingUnitOfWork,
)


def install_source_governance_api(
    app: FastAPI,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    settings: SourceGovernanceSettings,
) -> ManageSourceGovernance:
    """Install the admin service and routes; missing owner identity remains fail-closed."""
    unit_of_work = SqlAlchemyCatalogUnitOfWork(session_factory)
    authorizer = settings.create_authorizer()
    service = ManageSourceGovernance(unit_of_work, authorizer)
    app.state.source_governance_service = service
    app.state.source_governance_list_service = ListSourceGovernance(
        unit_of_work,
        authorizer,
    )
    app.state.source_governance_history_service = ListSourceGovernanceHistory(
        unit_of_work,
        authorizer,
    )
    app.state.opportunity_validation_profile_service = ManageOpportunityValidationProfiles(
        unit_of_work,
        authorizer,
    )
    app.state.opportunity_validation_profile_list_service = ListOpportunityValidationProfiles(
        unit_of_work,
        authorizer,
    )
    app.state.opportunity_validation_profile_history_service = (
        ListOpportunityValidationProfileHistory(unit_of_work, authorizer)
    )
    app.state.match_resolution_case_list_service = ListWaitingMatchResolutionCases(
        SqlAlchemyMatchingUnitOfWork(session_factory),
        authorizer,
    )
    app.state.match_resolution_case_open_list_service = ListOpenMatchResolutionCases(
        SqlAlchemyMatchingUnitOfWork(session_factory),
        authorizer,
    )
    app.state.match_resolution_case_detail_service = GetMatchResolutionCaseDetail(
        SqlAlchemyMatchingUnitOfWork(session_factory),
        authorizer,
    )
    app.state.opportunity_page_verification_service = ManageOpportunityPageVerifications(
        unit_of_work,
        authorizer,
    )
    if not getattr(app.state, "source_governance_router_installed", False):
        app.include_router(source_governance_router)
        app.state.source_governance_router_installed = True
    if not getattr(app.state, "match_resolution_cases_router_installed", False):
        app.include_router(match_resolution_cases_router)
        app.state.match_resolution_cases_router_installed = True
    if not getattr(app.state, "opportunity_page_verification_router_installed", False):
        app.include_router(opportunity_page_verification_router)
        app.state.opportunity_page_verification_router_installed = True
    if not getattr(app.state, "opportunity_validation_profiles_router_installed", False):
        app.include_router(opportunity_validation_profiles_router)
        app.state.opportunity_validation_profiles_router_installed = True
    return service


__all__ = ["install_source_governance_api"]
