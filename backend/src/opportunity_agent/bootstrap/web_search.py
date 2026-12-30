"""Install authenticated and source-governed transient Web search."""

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.api.v1 import search_planner_router, web_search_router
from opportunity_agent.application.use_cases.search_web import SearchWeb
from opportunity_agent.application.use_cases.source_governance import (
    EvaluateSourceUsage,
    RecordSourceOperationalStatus,
)
from opportunity_agent.configuration import WebSearchSettings
from opportunity_agent.persistence.transactions.catalog_unit_of_work import (
    SqlAlchemyCatalogUnitOfWork,
)


def install_web_search_api(
    app: FastAPI,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    settings: WebSearchSettings,
) -> SearchWeb:
    """Install the provider registry and governance-backed search use case."""
    unit_of_work = SqlAlchemyCatalogUnitOfWork(session_factory)
    registry = settings.create_registry()
    app.state.web_search_provider_registry = registry
    service = SearchWeb(
        provider_registry=registry,
        evaluate_source_usage=EvaluateSourceUsage(unit_of_work),
        record_operational_status=RecordSourceOperationalStatus(unit_of_work),
    )
    app.state.search_web_service = service
    if not getattr(app.state, "web_search_router_installed", False):
        app.include_router(web_search_router)
        app.state.web_search_router_installed = True
    if not getattr(app.state, "search_planner_router_installed", False):
        app.include_router(search_planner_router)
        app.state.search_planner_router_installed = True
    return service


__all__ = ["install_web_search_api"]
