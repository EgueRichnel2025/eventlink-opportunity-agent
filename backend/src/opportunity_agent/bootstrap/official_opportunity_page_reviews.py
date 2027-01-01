"""Bootstrap the project-owner official-provider page review workflow and route."""

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.api.v1 import akin_official_page_inspection_router
from opportunity_agent.api.v1.admin import official_opportunity_page_review_router
from opportunity_agent.application.use_cases.official_opportunity_verification import (
    InspectOfficialPageForAkin,
    ReviewOfficialOpportunityPage,
)
from opportunity_agent.application.use_cases.source_governance import (
    EvaluateSourceUsage,
    RecordSourceOperationalStatus,
)
from opportunity_agent.configuration import (
    OfficialOpportunityReviewSettings,
    SourceConnectorSettings,
    SourceGovernanceSettings,
)
from opportunity_agent.integrations.official_opportunity_fact_extractor import (
    OfficialOpportunityFactExtractor,
)
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
)
from opportunity_agent.persistence.transactions.catalog_unit_of_work import (
    SqlAlchemyCatalogUnitOfWork,
)
from opportunity_agent.persistence.transactions.official_page_review_unit_of_work import (
    SqlAlchemyOfficialPageReviewUnitOfWork,
)
from opportunity_agent.persistence.transactions.source_assertion_unit_of_work import (
    SqlAlchemySourceAssertionUnitOfWork,
)


def install_official_opportunity_page_review_api(
    app: FastAPI,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    provider_settings: OfficialOpportunityReviewSettings,
    connector_settings: SourceConnectorSettings,
    governance_settings: SourceGovernanceSettings,
) -> ReviewOfficialOpportunityPage:
    """Install a fail-closed owner-only review route backed by PostgreSQL transactions."""
    if getattr(app.state, "official_opportunity_page_review_service", None) is not None:
        raise RuntimeError("An official opportunity page review service is already installed.")

    approved_hosts = tuple(provider.hostname for provider in provider_settings.providers)
    page_fetcher = OfficialOpportunityPageFetcher(allowed_hosts=approved_hosts or None)
    catalog_unit_of_work = SqlAlchemyCatalogUnitOfWork(session_factory)
    service = ReviewOfficialOpportunityPage(
        evaluate_source_usage=EvaluateSourceUsage(catalog_unit_of_work),
        authorizer=governance_settings.create_authorizer(),
        catalog_unit_of_work=catalog_unit_of_work,
        source_assertion_unit_of_work=SqlAlchemySourceAssertionUnitOfWork(session_factory),
        official_page_review_unit_of_work=SqlAlchemyOfficialPageReviewUnitOfWork(session_factory),
        page_fetcher=page_fetcher,
        fact_extractor=OfficialOpportunityFactExtractor(),
    )
    app.state.official_opportunity_page_review_service = service
    app.state.akin_official_page_inspection_service = InspectOfficialPageForAkin(
        evaluate_source_usage=EvaluateSourceUsage(catalog_unit_of_work),
        record_operational_status=RecordSourceOperationalStatus(catalog_unit_of_work),
        page_fetcher=page_fetcher,
        fact_extractor=OfficialOpportunityFactExtractor(),
    )
    app.state.official_opportunity_review_settings = provider_settings
    app.state.source_connector_settings = connector_settings
    app.router.on_shutdown.append(page_fetcher.aclose)
    if not getattr(app.state, "official_opportunity_page_review_router_installed", False):
        app.include_router(official_opportunity_page_review_router)
        app.include_router(akin_official_page_inspection_router)
        app.state.official_opportunity_page_review_router_installed = True
    return service


__all__ = ["install_official_opportunity_page_review_api"]
