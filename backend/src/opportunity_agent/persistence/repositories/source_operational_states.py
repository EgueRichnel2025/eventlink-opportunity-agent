"""SQLAlchemy repository for the latest source operational observation."""

from typing import cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.application.ports.repositories.errors import RepositoryConcurrencyConflict
from opportunity_agent.domain.shared.errors import DomainError
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)
from opportunity_agent.persistence.errors import (
    PersistenceConcurrencyConflict,
    PersistenceMappingError,
    PersistenceResourceNotFound,
)
from opportunity_agent.persistence.models.source_governance import (
    SourceAuthorizationModel,
    SourceOperationalStateModel,
)


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _state_from_model(model: SourceOperationalStateModel) -> SourceOperationalState:
    try:
        return SourceOperationalState(
            source_id=EntityId(model.source_id),
            status=OperationalStatus(model.status),
            version=model.version,
            observed_at=model.observed_at,
            observed_by=model.observed_by,
            change_reason=model.change_reason,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored source operational state cannot be reconstructed."
        ) from error


class SqlAlchemySourceOperationalStateRepository:
    """Version-aware current-state repository with last-observation audit evidence."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_current(self, source_id: EntityId) -> SourceOperationalState | None:
        result = await self._session.execute(
            select(SourceOperationalStateModel).where(
                SourceOperationalStateModel.source_id == _uuid(source_id)
            )
        )
        model = result.scalar_one_or_none()
        return None if model is None else _state_from_model(model)

    async def get_current_many(
        self,
        source_ids: tuple[EntityId, ...],
    ) -> tuple[SourceOperationalState, ...]:
        """Load all existing current observations for one bounded registry page."""
        normalized_ids = tuple(dict.fromkeys(source_ids))
        if not normalized_ids:
            return ()
        result = await self._session.execute(
            select(SourceOperationalStateModel)
            .where(
                SourceOperationalStateModel.source_id.in_(
                    tuple(_uuid(source_id) for source_id in normalized_ids)
                )
            )
            .order_by(SourceOperationalStateModel.source_id)
        )
        return tuple(_state_from_model(model) for model in result.scalars().all())

    async def add_initial(self, state: SourceOperationalState) -> None:
        if state.version != 1:
            raise PersistenceConcurrencyConflict(
                "An initial operational state must begin at version one."
            )
        source_id = _uuid(state.source_id)
        existing = await self._session.execute(
            select(SourceOperationalStateModel.source_id).where(
                SourceOperationalStateModel.source_id == source_id
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise RepositoryConcurrencyConflict("The source already has an operational state.")
        registered = await self._session.execute(
            select(SourceAuthorizationModel.source_id).where(
                SourceAuthorizationModel.source_id == source_id
            )
        )
        if registered.scalar_one_or_none() is None:
            raise PersistenceResourceNotFound("SourceAuthorization", str(source_id))
        self._session.add(
            SourceOperationalStateModel(
                source_id=source_id,
                status=state.status.value,
                version=state.version,
                observed_at=state.observed_at,
                observed_by=state.observed_by,
                change_reason=state.change_reason,
            )
        )
        await self._session.flush()

    async def update(
        self, state: SourceOperationalState, *, expected_previous_version: int
    ) -> None:
        source_id = _uuid(state.source_id)
        result = await self._session.execute(
            select(SourceOperationalStateModel)
            .where(SourceOperationalStateModel.source_id == source_id)
            .with_for_update()
        )
        model = result.scalar_one_or_none()
        if model is None:
            raise PersistenceResourceNotFound("SourceOperationalState", str(source_id))
        if model.version != expected_previous_version:
            raise RepositoryConcurrencyConflict(
                "The source operational state changed before the observation was recorded."
            )
        if state.version != model.version + 1:
            raise PersistenceConcurrencyConflict(
                "An operational state update must increment its current version by one."
            )
        model.status = state.status.value
        model.version = state.version
        model.observed_at = state.observed_at
        model.observed_by = state.observed_by
        model.change_reason = state.change_reason
        await self._session.flush()
