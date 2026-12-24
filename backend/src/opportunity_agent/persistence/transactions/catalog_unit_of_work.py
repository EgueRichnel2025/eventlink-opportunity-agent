"""SQLAlchemy unit of work for source publication and canonical catalog transactions."""

from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.application.ports.repositories import (
    OpportunityPageVerificationRepository,
)
from opportunity_agent.application.ports.repositories.catalog_repositories import (
    CanonicalOpportunityRepository,
    SourceItemObservationRepository,
    SourceItemRepository,
)
from opportunity_agent.application.ports.repositories.source_discovery_cursor_repository import (
    SourceDiscoveryCursorRepository,
)
from opportunity_agent.application.ports.repositories.source_governance_repositories import (
    SourceAuthorizationRepository,
)
from opportunity_agent.application.ports.repositories.source_operational_state_repository import (
    SourceOperationalStateRepository,
)
from opportunity_agent.persistence.repositories.catalog import (
    SqlAlchemyCanonicalOpportunityRepository,
    SqlAlchemySourceItemRepository,
)
from opportunity_agent.persistence.repositories.opportunity_page_verifications import (
    SqlAlchemyOpportunityPageVerificationRepository,
)
from opportunity_agent.persistence.repositories.source_authorizations import (
    SqlAlchemySourceAuthorizationRepository,
)
from opportunity_agent.persistence.repositories.source_discovery_cursors import (
    SqlAlchemySourceDiscoveryCursorRepository,
)
from opportunity_agent.persistence.repositories.source_item_observations import (
    SqlAlchemySourceItemObservationRepository,
)
from opportunity_agent.persistence.repositories.source_operational_states import (
    SqlAlchemySourceOperationalStateRepository,
)


class SqlAlchemyCatalogUnitOfWork:
    """One short-lived AsyncSession shared by catalog repositories."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None
        self._source_authorizations: SourceAuthorizationRepository | None = None
        self._page_verifications: OpportunityPageVerificationRepository | None = None
        self._source_operational_states: SourceOperationalStateRepository | None = None
        self._source_discovery_cursors: SourceDiscoveryCursorRepository | None = None
        self._source_items: SourceItemRepository | None = None
        self._opportunities: CanonicalOpportunityRepository | None = None
        self._source_item_observations: SourceItemObservationRepository | None = None
        self._committed = False

    @property
    def page_verifications(self) -> OpportunityPageVerificationRepository:
        """Repository for page-inspection observations and human review decisions."""
        if self._page_verifications is None:
            raise RuntimeError("Catalog unit of work has not been entered.")
        return self._page_verifications

    @property
    def source_authorizations(self) -> SourceAuthorizationRepository:
        """Repository for source authorization and immutable review decisions."""
        if self._source_authorizations is None:
            raise RuntimeError("Catalog unit of work has not been entered.")
        return self._source_authorizations

    @property
    def source_operational_states(self) -> SourceOperationalStateRepository:
        """Repository for the latest persisted technical status of each source."""
        if self._source_operational_states is None:
            raise RuntimeError("Catalog unit of work has not been entered.")
        return self._source_operational_states

    @property
    def source_discovery_cursors(self) -> SourceDiscoveryCursorRepository:
        """Repository for resumable provider pagination state."""
        if self._source_discovery_cursors is None:
            raise RuntimeError("Catalog unit of work has not been entered.")
        return self._source_discovery_cursors

    @property
    def source_items(self) -> SourceItemRepository:
        """Repository for stable publication identities and immutable source versions."""
        if self._source_items is None:
            raise RuntimeError("Catalog unit of work has not been entered.")
        return self._source_items

    @property
    def source_item_observations(self) -> SourceItemObservationRepository:
        """Repository for append-only source acquisition observations."""
        if self._source_item_observations is None:
            raise RuntimeError("Catalog unit of work has not been entered.")
        return self._source_item_observations

    @property
    def opportunities(self) -> CanonicalOpportunityRepository:
        """Repository for canonical opportunity snapshots and source associations."""
        if self._opportunities is None:
            raise RuntimeError("Catalog unit of work has not been entered.")
        return self._opportunities

    async def __aenter__(self) -> Self:
        if self._session is not None:
            raise RuntimeError("Catalog unit of work cannot be entered twice.")
        session = self._session_factory()
        try:
            await session.begin()
        except BaseException:
            await session.close()
            raise
        self._session = session
        self._source_authorizations = SqlAlchemySourceAuthorizationRepository(session)
        self._page_verifications = SqlAlchemyOpportunityPageVerificationRepository(session)
        self._source_operational_states = SqlAlchemySourceOperationalStateRepository(session)
        self._source_discovery_cursors = SqlAlchemySourceDiscoveryCursorRepository(session)
        self._source_items = SqlAlchemySourceItemRepository(session)
        self._opportunities = SqlAlchemyCanonicalOpportunityRepository(session)
        self._source_item_observations = SqlAlchemySourceItemObservationRepository(session)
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
            self._source_authorizations = None
            self._page_verifications = None
            self._source_operational_states = None
            self._source_discovery_cursors = None
            self._source_items = None
            self._opportunities = None
            self._source_item_observations = None
            self._committed = False

    async def commit(self) -> None:
        """Commit governance, source versions, observations and opportunity links atomically."""
        session = self._session
        if session is None:
            raise RuntimeError("Catalog unit of work must be entered before commit.")
        if self._committed:
            raise RuntimeError("Catalog unit of work has already been committed.")
        await session.commit()
        self._committed = True
