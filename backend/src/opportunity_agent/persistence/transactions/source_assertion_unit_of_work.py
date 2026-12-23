"""SQLAlchemy unit of work for source-versioned assertions and evidence."""

from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.application.ports.repositories.source_assertion_repository import (
    SourceAssertionRepository,
)
from opportunity_agent.persistence.repositories.source_assertions import (
    SqlAlchemySourceAssertionRepository,
)


class SqlAlchemySourceAssertionUnitOfWork:
    """One short-lived PostgreSQL session for one complete extraction batch."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None
        self._source_assertions: SourceAssertionRepository | None = None
        self._committed = False

    @property
    def source_assertions(self) -> SourceAssertionRepository:
        if self._source_assertions is None:
            raise RuntimeError("Source assertion unit of work has not been entered.")
        return self._source_assertions

    async def __aenter__(self) -> Self:
        if self._session is not None:
            raise RuntimeError("Source assertion unit of work cannot be entered twice.")
        session = self._session_factory()
        try:
            await session.begin()
        except BaseException:
            await session.close()
            raise
        self._session = session
        self._source_assertions = SqlAlchemySourceAssertionRepository(session)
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
            self._source_assertions = None
            self._committed = False

    async def commit(self) -> None:
        session = self._session
        if session is None:
            raise RuntimeError("Source assertion unit of work must be entered before commit.")
        if self._committed:
            raise RuntimeError("Source assertion unit of work has already been committed.")
        await session.commit()
        self._committed = True
