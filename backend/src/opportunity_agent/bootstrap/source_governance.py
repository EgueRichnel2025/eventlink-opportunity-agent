"""Bootstrap the PostgreSQL-backed source governance administrative API."""

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.api.v1.admin import source_governance_router
from opportunity_agent.application.use_cases.source_governance import ManageSourceGovernance
from opportunity_agent.configuration import SourceGovernanceSettings
from opportunity_agent.persistence.transactions.catalog_unit_of_work import (
    SqlAlchemyCatalogUnitOfWork,
)


def install_source_governance_api(
    app: FastAPI,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    settings: SourceGovernanceSettings,
) -> ManageSourceGovernance:
    """Install the admin service and routes; missing owner identity remains fail-closed."""
    service = ManageSourceGovernance(
        SqlAlchemyCatalogUnitOfWork(session_factory),
        settings.create_authorizer(),
    )
    app.state.source_governance_service = service
    if not getattr(app.state, "source_governance_router_installed", False):
        app.include_router(source_governance_router)
        app.state.source_governance_router_installed = True
    return service


__all__ = ["install_source_governance_api"]
