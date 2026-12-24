"""Bootstrap tests for page-verification administration routes and service wiring."""

from typing import cast

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.api.dependencies import get_manage_opportunity_page_verifications
from opportunity_agent.application.use_cases.page_verification import (
    ManageOpportunityPageVerifications,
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

    service = get_manage_opportunity_page_verifications(type("RequestStub", (), {"app": app})())
    assert isinstance(service, ManageOpportunityPageVerifications)
    schema = app.openapi()
    assert "/api/v1/admin/opportunities/{opportunity_id}/page-verifications" in schema["paths"]
    assert "/api/v1/admin/page-verifications/{verification_id}/review" in schema["paths"]

    first_route_count = len(app.routes)
    install_source_governance_api(
        app,
        session_factory=session_factory,
        settings=settings,
    )
    assert len(app.routes) == first_route_count
