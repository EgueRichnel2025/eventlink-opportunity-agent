"""Install the owner-only PostgreSQL-backed Job History read API."""

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.api.v1.admin import job_history_router
from opportunity_agent.application.use_cases.job_history import GetJobHistory, ListJobHistory
from opportunity_agent.configuration import SourceGovernanceSettings
from opportunity_agent.persistence.transactions.job_history_unit_of_work import (
    SqlAlchemyJobHistoryUnitOfWork,
)


def install_job_history_api(
    app: FastAPI,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    settings: SourceGovernanceSettings,
) -> tuple[ListJobHistory, GetJobHistory]:
    """Install read services using the existing fail-closed project-owner identity policy."""
    authorizer = settings.create_authorizer()

    def unit_of_work_factory() -> SqlAlchemyJobHistoryUnitOfWork:
        return SqlAlchemyJobHistoryUnitOfWork(session_factory)

    list_service = ListJobHistory(unit_of_work_factory, authorizer)
    detail_service = GetJobHistory(unit_of_work_factory, authorizer)
    app.state.job_history_list_service = list_service
    app.state.job_history_detail_service = detail_service
    if not getattr(app.state, "job_history_router_installed", False):
        app.include_router(job_history_router)
        app.state.job_history_router_installed = True
    return list_service, detail_service


__all__ = ["install_job_history_api"]
