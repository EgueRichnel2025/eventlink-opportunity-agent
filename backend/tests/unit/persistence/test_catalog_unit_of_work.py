"""Tests for the shared SQLAlchemy catalog transaction boundary."""

from unittest.mock import AsyncMock, Mock

import pytest

from opportunity_agent.persistence.transactions import SqlAlchemyCatalogUnitOfWork


class FakeAsyncSession:
    """Small session double that records transaction lifecycle calls."""

    def __init__(self) -> None:
        self.begin = AsyncMock()
        self.commit = AsyncMock()
        self.rollback = AsyncMock()
        self.close = AsyncMock()
        self.add = Mock()
        self.add_all = Mock()
        self.flush = AsyncMock()
        self.execute = AsyncMock()


@pytest.mark.asyncio
async def test_catalog_unit_of_work_shares_one_session_between_repositories() -> None:
    session = FakeAsyncSession()
    factory = Mock(return_value=session)
    unit_of_work = SqlAlchemyCatalogUnitOfWork(factory)

    async with unit_of_work as transaction:
        assert transaction is unit_of_work
        assert transaction.source_authorizations._session is session
        assert transaction.source_operational_states._session is session
        assert transaction.source_items._session is session
        assert transaction.source_item_observations._session is session
        assert transaction.opportunities._session is session
        assert transaction.opportunity_validation_profiles._session is session
        assert transaction.source_assertions._session is session
        assert transaction.source_item_validation_assessments._session is session
        await transaction.commit()

    factory.assert_called_once_with()
    session.begin.assert_awaited_once()
    session.commit.assert_awaited_once()
    session.rollback.assert_not_awaited()
    session.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_catalog_unit_of_work_rolls_back_when_exception_escapes() -> None:
    session = FakeAsyncSession()
    unit_of_work = SqlAlchemyCatalogUnitOfWork(Mock(return_value=session))

    with pytest.raises(RuntimeError, match="catalog mutation failed"):
        async with unit_of_work:
            raise RuntimeError("catalog mutation failed")

    session.commit.assert_not_awaited()
    session.rollback.assert_awaited_once()
    session.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_catalog_unit_of_work_rolls_back_when_commit_is_omitted() -> None:
    session = FakeAsyncSession()
    unit_of_work = SqlAlchemyCatalogUnitOfWork(Mock(return_value=session))

    async with unit_of_work:
        pass

    session.commit.assert_not_awaited()
    session.rollback.assert_awaited_once()
    session.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_catalog_unit_of_work_rejects_repository_access_outside_transaction() -> None:
    session = FakeAsyncSession()
    unit_of_work = SqlAlchemyCatalogUnitOfWork(Mock(return_value=session))

    with pytest.raises(RuntimeError, match="has not been entered"):
        _ = unit_of_work.source_authorizations
    with pytest.raises(RuntimeError, match="has not been entered"):
        _ = unit_of_work.source_items
    with pytest.raises(RuntimeError, match="has not been entered"):
        _ = unit_of_work.source_item_observations
    with pytest.raises(RuntimeError, match="has not been entered"):
        _ = unit_of_work.opportunities
    with pytest.raises(RuntimeError, match="has not been entered"):
        _ = unit_of_work.opportunity_validation_profiles
    with pytest.raises(RuntimeError, match="has not been entered"):
        _ = unit_of_work.source_assertions
    with pytest.raises(RuntimeError, match="has not been entered"):
        _ = unit_of_work.source_item_validation_assessments
    with pytest.raises(RuntimeError, match="must be entered before commit"):
        await unit_of_work.commit()

    session.begin.assert_not_awaited()
    session.close.assert_not_awaited()
