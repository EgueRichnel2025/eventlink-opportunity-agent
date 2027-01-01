"""PostgreSQL repository for concurrency-safe source discovery pagination."""

from typing import cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.application.contracts.source_discovery_cursor import SourceDiscoveryCursor
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.persistence.errors import (
    PersistenceConcurrencyConflict,
    PersistenceMappingError,
)
from opportunity_agent.persistence.models.source_discovery import SourceDiscoveryCursorModel


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _from_model(model: SourceDiscoveryCursorModel) -> SourceDiscoveryCursor:
    try:
        return SourceDiscoveryCursor(
            source_id=EntityId(model.source_id),
            query_fingerprint=model.query_fingerprint,
            next_start_record_num=model.next_start_record_num,
            total_results=model.total_results,
            last_page_start_record_num=model.last_page_start_record_num,
            last_page_size=model.last_page_size,
            last_page_fingerprint=model.last_page_fingerprint,
            updated_at=model.updated_at,
            next_cursor_token=model.next_cursor_token,
        )
    except (TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored source discovery cursor cannot be reconstructed."
        ) from error


class SqlAlchemySourceDiscoveryCursorRepository:
    """Read cursor state and atomically compare-and-swap its next page offset."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_current(
        self, source_id: EntityId, query_fingerprint: str
    ) -> SourceDiscoveryCursor | None:
        result = await self._session.execute(
            select(SourceDiscoveryCursorModel).where(
                SourceDiscoveryCursorModel.source_id == _uuid(source_id),
                SourceDiscoveryCursorModel.query_fingerprint == query_fingerprint,
            )
        )
        model = result.scalar_one_or_none()
        return None if model is None else _from_model(model)

    async def advance(
        self,
        cursor: SourceDiscoveryCursor,
        *,
        expected_start_record_num: int,
        expected_cursor_token: str | None = None,
    ) -> None:
        if type(expected_start_record_num) is not int or expected_start_record_num < 0:
            raise PersistenceConcurrencyConflict("Expected discovery offset must be non-negative.")
        values = {
            "source_id": _uuid(cursor.source_id),
            "query_fingerprint": cursor.query_fingerprint,
            "next_start_record_num": cursor.next_start_record_num,
            "total_results": cursor.total_results,
            "last_page_start_record_num": cursor.last_page_start_record_num,
            "last_page_size": cursor.last_page_size,
            "last_page_fingerprint": cursor.last_page_fingerprint,
            "next_cursor_token": cursor.next_cursor_token,
            "updated_at": cursor.updated_at,
        }
        statement = insert(SourceDiscoveryCursorModel).values(**values)
        token_match = (
            SourceDiscoveryCursorModel.next_cursor_token.is_(None)
            if expected_cursor_token is None
            else SourceDiscoveryCursorModel.next_cursor_token == expected_cursor_token
        )
        statement = statement.on_conflict_do_update(
            index_elements=[
                SourceDiscoveryCursorModel.source_id,
                SourceDiscoveryCursorModel.query_fingerprint,
            ],
            set_={
                key: value
                for key, value in values.items()
                if key not in {"source_id", "query_fingerprint"}
            },
            where=(
                (SourceDiscoveryCursorModel.next_start_record_num == expected_start_record_num)
                & token_match
            ),
        ).returning(SourceDiscoveryCursorModel.source_id)
        result = await self._session.execute(statement)
        if result.scalar_one_or_none() is None:
            raise PersistenceConcurrencyConflict(
                "The source discovery cursor advanced while this page was being processed."
            )
        await self._session.flush()


__all__ = ["SqlAlchemySourceDiscoveryCursorRepository"]
