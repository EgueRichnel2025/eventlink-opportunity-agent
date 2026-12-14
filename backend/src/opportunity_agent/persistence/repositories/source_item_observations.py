"""SQLAlchemy repository for append-only source acquisition observations."""

from typing import cast
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_items.entities.source_item_observation import (
    SourceItemObservation,
)
from opportunity_agent.persistence.models.catalog import SourceItemObservationModel


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


class SqlAlchemySourceItemObservationRepository:
    """Append observations without mutating source-item content versions."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, observation: SourceItemObservation) -> None:
        provenance = observation.provenance
        self._session.add(
            SourceItemObservationModel(
                observation_id=_uuid(observation.observation_id),
                source_item_id=_uuid(observation.source_item_id),
                source_item_version=observation.source_item_version,
                connector_id=provenance.connector_id,
                original_url=provenance.original_url,
                query_id=_uuid(provenance.query_id) if provenance.query_id else None,
                job_id=_uuid(provenance.job_id) if provenance.job_id else None,
                retrieved_at=provenance.retrieved_at,
            )
        )
        await self._session.flush()
