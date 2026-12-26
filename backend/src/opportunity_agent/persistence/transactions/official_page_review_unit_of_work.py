"""SQLAlchemy unit of work for immutable official-provider page reviews."""

from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.application.ports.repositories.official_page_review_repository import (
    OfficialPageReviewRepository,
)
from opportunity_agent.persistence.repositories.official_page_reviews import (
    SqlAlchemyOfficialPageReviewRepository,
)


class SqlAlchemyOfficialPageReviewUnitOfWork:
    """One short-lived PostgreSQL session for a single official page review."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None
        self._official_page_reviews: OfficialPageReviewRepository | None = None
        self._committed = False

    @property
    def official_page_reviews(self) -> OfficialPageReviewRepository:
        if self._official_page_reviews is None:
            raise RuntimeError("Official page review unit of work has not been entered.")
        return self._official_page_reviews

    async def __aenter__(self) -> Self:
        if self._session is not None:
            raise RuntimeError("Official page review unit of work cannot be entered twice.")
        session = self._session_factory()
        try:
            await session.begin()
        except BaseException:
            await session.close()
            raise
        self._session = session
        self._official_page_reviews = SqlAlchemyOfficialPageReviewRepository(session)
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
            self._official_page_reviews = None
            self._committed = False

    async def commit(self) -> None:
        session = self._session
        if session is None:
            raise RuntimeError("Official page review unit of work must be entered before commit.")
        if self._committed:
            raise RuntimeError("Official page review unit of work has already been committed.")
        await session.commit()
        self._committed = True
