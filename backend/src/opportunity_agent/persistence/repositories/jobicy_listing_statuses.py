"""Persistence for Jobicy listing lifecycle checks and active-catalog filtering."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import BigInteger, cast, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.jobicy_api_connector import JobicyListingStatus
from opportunity_agent.persistence.models import SourceItemModel, SourceItemVersionModel
from opportunity_agent.persistence.models.jobicy_listing_status import (
    JobicyListingStatusHistoryModel,
    JobicyListingStatusModel,
)


class SqlAlchemyJobicyListingStatusRepository:
    """Store current status for fast filtering and append every received observation."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_external_job_ids(
        self,
        source_id: EntityId,
        *,
        after_job_id: int | None,
        limit: int,
    ) -> tuple[int, ...]:
        """Return a stable page of numeric Jobicy IDs currently stored for a source."""
        numeric_external_id = cast(SourceItemModel.external_item_id, BigInteger)
        statement = (
            select(SourceItemModel.external_item_id)
            .join(
                SourceItemVersionModel,
                (SourceItemVersionModel.source_item_id == SourceItemModel.source_item_id)
                & (SourceItemVersionModel.version == SourceItemModel.current_version),
            )
            .where(
                SourceItemModel.source_id == source_id,
                SourceItemVersionModel.connector_id == "jobicy-public-jobs-api-v1",
                SourceItemModel.external_item_id.is_not(None),
            )
            .order_by(numeric_external_id)
            .limit(limit)
        )
        if after_job_id is not None:
            statement = statement.where(numeric_external_id > after_job_id)
        result = await self._session.execute(statement)
        identifiers: list[int] = []
        for raw in result.scalars().all():
            if isinstance(raw, str) and raw.isdigit() and int(raw) > 0:
                identifiers.append(int(raw))
        return tuple(identifiers)

    async def record_statuses(
        self,
        source_id: EntityId,
        statuses: dict[int, JobicyListingStatus],
        *,
        checked_at: datetime,
    ) -> None:
        """Upsert the current state and append an immutable observation per job ID."""
        if not statuses:
            return
        if checked_at.tzinfo is None or checked_at.utcoffset() is None:
            raise ValueError("Jobicy status timestamp must be timezone-aware.")
        rows = [
            {
                "source_id": source_id,
                "external_job_id": str(job_id),
                "status": status.value,
                "checked_at": checked_at,
            }
            for job_id, status in sorted(statuses.items())
        ]
        self._session.add_all(
            [
                JobicyListingStatusHistoryModel(
                    observation_id=uuid4(),
                    source_id=row["source_id"],
                    external_job_id=row["external_job_id"],
                    status=row["status"],
                    checked_at=checked_at,
                )
                for row in rows
            ]
        )
        statement = insert(JobicyListingStatusModel).values(rows)
        statement = statement.on_conflict_do_update(
            index_elements=[
                JobicyListingStatusModel.source_id,
                JobicyListingStatusModel.external_job_id,
            ],
            set_={
                "status": statement.excluded.status,
                "checked_at": statement.excluded.checked_at,
            },
        )
        await self._session.execute(statement)


__all__ = ["SqlAlchemyJobicyListingStatusRepository"]
