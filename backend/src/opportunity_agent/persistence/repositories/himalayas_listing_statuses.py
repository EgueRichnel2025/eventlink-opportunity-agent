"""Persistence for Himalayas listing lifecycle checks and catalogue filtering."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.himalayas_remote_jobs_api_connector import (
    HimalayasListingStatus,
)
from opportunity_agent.persistence.models import SourceItemModel, SourceItemVersionModel
from opportunity_agent.persistence.models.himalayas_listing_status import (
    HimalayasListingStatusHistoryModel,
    HimalayasListingStatusModel,
)


class SqlAlchemyHimalayasListingStatusRepository:
    """Store current provider state and append immutable status observations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_external_job_ids(
        self,
        source_id: EntityId,
        *,
        stale_before: datetime,
        limit: int,
    ) -> tuple[str, ...]:
        """Return one bounded batch that has never been checked or is stale."""
        if stale_before.tzinfo is None or stale_before.utcoffset() is None:
            raise ValueError("Himalayas stale-before timestamp must be timezone-aware.")
        if not 1 <= limit <= 50:
            raise ValueError("Himalayas status batch size must be between 1 and 50.")
        statement = (
            select(SourceItemModel.external_item_id)
            .join(
                SourceItemVersionModel,
                (SourceItemVersionModel.source_item_id == SourceItemModel.source_item_id)
                & (SourceItemVersionModel.version == SourceItemModel.current_version),
            )
            .outerjoin(
                HimalayasListingStatusModel,
                (HimalayasListingStatusModel.source_id == SourceItemModel.source_id)
                & (HimalayasListingStatusModel.external_job_id == SourceItemModel.external_item_id),
            )
            .where(
                SourceItemModel.source_id == source_id,
                SourceItemVersionModel.connector_id == "himalayas-remote-jobs-public-api-v1",
                SourceItemModel.external_item_id.is_not(None),
                or_(
                    HimalayasListingStatusModel.external_job_id.is_(None),
                    HimalayasListingStatusModel.checked_at < stale_before,
                ),
            )
            .order_by(SourceItemModel.external_item_id.asc())
            .limit(limit)
        )
        result = await self._session.execute(statement)
        return tuple(value for value in result.scalars().all() if isinstance(value, str))

    async def record_statuses(
        self,
        source_id: EntityId,
        statuses: dict[str, HimalayasListingStatus],
        *,
        checked_at: datetime,
    ) -> None:
        """Upsert current states while appending immutable observations."""
        if not statuses:
            return
        if checked_at.tzinfo is None or checked_at.utcoffset() is None:
            raise ValueError("Himalayas status timestamp must be timezone-aware.")
        rows = [
            {
                "source_id": source_id,
                "external_job_id": external_id,
                "status": status.value,
                "checked_at": checked_at,
            }
            for external_id, status in sorted(statuses.items())
        ]
        self._session.add_all(
            [
                HimalayasListingStatusHistoryModel(
                    observation_id=uuid4(),
                    source_id=row["source_id"],
                    external_job_id=row["external_job_id"],
                    status=row["status"],
                    checked_at=checked_at,
                )
                for row in rows
            ]
        )
        statement = insert(HimalayasListingStatusModel).values(rows)
        statement = statement.on_conflict_do_update(
            index_elements=[
                HimalayasListingStatusModel.source_id,
                HimalayasListingStatusModel.external_job_id,
            ],
            set_={
                "status": statement.excluded.status,
                "checked_at": statement.excluded.checked_at,
            },
        )
        await self._session.execute(statement)


__all__ = ["SqlAlchemyHimalayasListingStatusRepository"]
