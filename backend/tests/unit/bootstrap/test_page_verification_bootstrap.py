"""Bootstrap tests for page-verification administration routes and service wiring."""

from typing import cast

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.api.dependencies import (
    get_list_opportunity_validation_profile_history,
    get_list_opportunity_validation_profiles,
    get_list_source_governance,
    get_list_source_governance_history,
    get_manage_opportunity_page_verifications,
    get_manage_opportunity_validation_profiles,
)
from opportunity_agent.api.dependencies.match_resolution_cases import (
    get_list_open_match_resolution_cases,
    get_list_waiting_match_resolution_cases,
    get_match_resolution_case_detail,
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
)
from opportunity_agent.application.use_cases.source_item_matching import (
    GetMatchResolutionCaseDetail,
    ListOpenMatchResolutionCases,
    ListWaitingMatchResolutionCases,
)
from opportunity_agent.bootstrap.source_governance import install_source_governance_api
from opportunity_agent.configuration import SourceGovernanceSettings


def test_source_governance_bootstrap_installs_page_history_and_review_routes() -> None:
    app = FastAPI()
    session_factory = cast(async_sessionmaker[AsyncSession], object())
    settings = SourceGovernanceSettings(
        owner_issuer="https://identity.example/realms/eventlink",
        owner_subject="project-owner",
    )

    install_source_governance_api(
        app,
        session_factory=session_factory,
        settings=settings,
    )

    request = type("RequestStub", (), {"app": app})()
    service = get_manage_opportunity_page_verifications(request)
    assert isinstance(service, ManageOpportunityPageVerifications)
    list_service = get_list_source_governance(request)
    assert isinstance(list_service, ListSourceGovernance)
    history_service = get_list_source_governance_history(request)
    assert isinstance(history_service, ListSourceGovernanceHistory)
    resolution_case_service = get_list_waiting_match_resolution_cases(request)
    assert isinstance(resolution_case_service, ListWaitingMatchResolutionCases)
    open_resolution_case_service = get_list_open_match_resolution_cases(request)
    assert isinstance(open_resolution_case_service, ListOpenMatchResolutionCases)
    detail_resolution_case_service = get_match_resolution_case_detail(request)
    assert isinstance(detail_resolution_case_service, GetMatchResolutionCaseDetail)
    validation_profile_service = get_manage_opportunity_validation_profiles(request)
    assert isinstance(validation_profile_service, ManageOpportunityValidationProfiles)
    validation_profile_list_service = get_list_opportunity_validation_profiles(request)
    assert isinstance(validation_profile_list_service, ListOpportunityValidationProfiles)
    validation_profile_history_service = get_list_opportunity_validation_profile_history(request)
    assert isinstance(validation_profile_history_service, ListOpportunityValidationProfileHistory)
    schema = app.openapi()
    assert "/api/v1/admin/sources" in schema["paths"]
    assert "/api/v1/admin/opportunity-validation-profiles" in schema["paths"]
    assert "/api/v1/admin/opportunity-validation-profiles/{profile_id}/history" in schema["paths"]
    assert "get" in schema["paths"]["/api/v1/admin/sources"]
    assert "/api/v1/admin/sources/{source_id}/history" in schema["paths"]
    assert "/api/v1/admin/match-resolution-cases/waiting" in schema["paths"]
    assert "/api/v1/admin/match-resolution-cases/open" in schema["paths"]
    assert "/api/v1/admin/match-resolution-cases/{case_id}" in schema["paths"]
    assert "/api/v1/admin/opportunities/{opportunity_id}/page-verifications" in schema["paths"]
    assert "/api/v1/admin/page-verifications/{verification_id}/review" in schema["paths"]

    first_route_count = len(app.routes)
    install_source_governance_api(
        app,
        session_factory=session_factory,
        settings=settings,
    )
    assert len(app.routes) == first_route_count
