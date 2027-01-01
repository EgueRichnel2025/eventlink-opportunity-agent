"""Install the read-only opportunity catalog API against configured official API sources."""

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.api.v1.opportunities import opportunity_catalog_router
from opportunity_agent.application.use_cases.source_item_catalog import ListSourceItems
from opportunity_agent.configuration import (
    OpportunityCatalogServiceAuthSettings,
    SourceConnectorSettings,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.messaging.source_connector_task_service import SourceConnectorTaskService
from opportunity_agent.persistence.transactions.catalog_unit_of_work import (
    SqlAlchemyCatalogUnitOfWork,
)


def install_opportunity_catalog_api(
    app: FastAPI,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    settings: SourceConnectorSettings,
    service_auth_settings: OpportunityCatalogServiceAuthSettings,
) -> ListSourceItems:
    """Install a read service over all operator-configured official API source IDs."""
    service = ListSourceItems(SqlAlchemyCatalogUnitOfWork(session_factory))
    app.state.opportunity_catalog_service = service
    app.state.opportunity_catalog_service_token = (
        service_auth_settings.service_token.get_secret_value()
        if service_auth_settings.service_token is not None
        else None
    )
    app.state.opportunity_catalog_source_ids = tuple(
        EntityId(source_id) for source_id in settings.catalog_source_ids
    )
    if settings.edx_course_catalog is not None:
        edx_registry = settings.create_registry(source_id=settings.edx_course_catalog.source_id)
        app.state.edx_course_discovery_service = SourceConnectorTaskService(
            edx_registry,
            session_factory,
        )
        app.router.on_shutdown.append(edx_registry.aclose)
    if not getattr(app.state, "opportunity_catalog_router_installed", False):
        app.include_router(opportunity_catalog_router)
        app.state.opportunity_catalog_router_installed = True
    return service


__all__ = ["install_opportunity_catalog_api"]
