"""SQLAlchemy unit of work for operational job-history transactions."""

from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.application.ports.repositories.job_history_repository import (
    JobHistoryRepository,
)
from opportunity_agent.persistence.repositories.job_history import (
    SqlAlchemyJobHistoryRepository,
)


class SqlAlchemyJobHistoryUnitOfWork:
    """One short-lived PostgreSQL session shared by job-history reads or writes."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None
        self._job_history: JobHistoryRepository | None = None
        self._committed = False

    @property
    def job_history(self) -> JobHistoryRepository:
        """Repository for run summaries and immutable execution events."""
        if self._job_history is None:
            raise RuntimeError("Job history unit of work has not been entered.")
        return self._job_history

    async def __aenter__(self) -> Self:
        if self._session is not None:
            raise RuntimeError("Job history unit of work cannot be entered twice.")
        session = self._session_factory()
        try:
            await session.begin()
        except BaseException:
            await session.close()
            raise
        self._session = session
        self._job_history = SqlAlchemyJobHistoryRepository(session)
        self._committed = False
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        session = self._session
        if session is None:
            return
        try:
            if exc_type is not None or not self._committed:
                await session.rollback()
        finally:
            await session.close()
            self._session = None
            self._job_history = None
            self._committed = False

    async def commit(self) -> None:
        session = self._session
        if session is None:
            raise RuntimeError("Job history unit of work must be entered before commit.")
        if self._committed:
            raise RuntimeError("Job history unit of work has already been committed.")
        await session.commit()
        self._committed = True


__all__ = ["SqlAlchemyJobHistoryUnitOfWork"]
