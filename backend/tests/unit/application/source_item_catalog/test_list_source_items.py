"""Governance tests for the user-facing source-publication catalog."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from opportunity_agent.application.contracts.queries.list_source_items import (
    ListSourceItemsQuery,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.use_cases.source_item_catalog import ListSourceItems
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)

NOW = datetime.now(UTC)


def authorization_for(operation: SourceOperation) -> SourceAuthorizationRevision:
    """Build one currently reviewed, exact Grants.gov permission."""
    source = SourceAuthorization.register("Grants.gov Public Opportunities API").approve(
        scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.OFFICIAL_API,
                        operation=operation,
                        content_type="application/json",
                        purpose="opportunity_discovery",
                    )
                }
            )
        ),
        policy_reference="https://www.grants.gov/api/terms-conditions",
        policy_version="test",
        reviewed_at=NOW,
        review_due_at=NOW + timedelta(days=30),
    )
    return SourceAuthorizationRevision(
        authorization=source,
        version=2,
        recorded_at=NOW,
        decided_by="test-owner",
        change_reason="test approval",
    )


class FakeSourceItemRepository:
    def __init__(self, rows: tuple[object, ...]) -> None:
        self.rows = rows
        self.calls: list[dict[str, object]] = []

    async def list_current_by_source(
        self,
        source_id,
        *,
        limit: int,
        offset: int,
        search: str | None = None,
    ):
        self.calls.append(
            {
                "source_id": source_id,
                "limit": limit,
                "offset": offset,
                "search": search,
            }
        )
        return self.rows


class FakeUnitOfWork:
    def __init__(
        self,
        authorization: SourceAuthorizationRevision,
        rows: tuple[object, ...] = (),
    ) -> None:
        self.source_items = FakeSourceItemRepository(rows)
        self.source_authorizations = SimpleNamespace(get_current=self._get_authorization)
        self.source_operational_states = SimpleNamespace(get_current=self._get_operational_state)
        self._authorization = authorization

    async def _get_authorization(self, source_id):
        assert source_id == self._authorization.authorization.source_id
        return self._authorization

    async def _get_operational_state(self, source_id):
        assert source_id == self._authorization.authorization.source_id
        return SimpleNamespace(status=OperationalStatus.ENABLED)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None


@pytest.mark.asyncio
async def test_catalog_reads_only_after_explicit_redistribution_approval() -> None:
    revision = authorization_for(SourceOperation.REDISTRIBUTE_CONTENT)
    first = object()
    second = object()
    unit_of_work = FakeUnitOfWork(revision, (first, second))
    query = ListSourceItemsQuery(
        source_id=revision.authorization.source_id,
        limit=1,
        offset=5,
        search="artificial intelligence",
    )

    result = await ListSourceItems(unit_of_work).execute(query)

    assert result.items == (first,)
    assert result.limit == 1
    assert result.offset == 5
    assert result.has_more is True
    assert unit_of_work.source_items.calls == [
        {
            "source_id": revision.authorization.source_id,
            "limit": 2,
            "offset": 5,
            "search": "artificial intelligence",
        }
    ]


@pytest.mark.asyncio
async def test_catalog_refuses_analysis_permission_without_display_permission() -> None:
    revision = authorization_for(SourceOperation.ANALYZE_CONTENT)
    unit_of_work = FakeUnitOfWork(revision)

    with pytest.raises(SourceUsageDenied) as captured:
        await ListSourceItems(unit_of_work).execute(
            ListSourceItemsQuery(source_id=revision.authorization.source_id)
        )

    assert captured.value.reason.value == "OPERATION_OUTSIDE_SCOPE"
    assert unit_of_work.source_items.calls == []


def test_catalog_query_bounds_pagination_and_search_length() -> None:
    source_id = new_entity_id()

    with pytest.raises(ValueError):
        ListSourceItemsQuery(source_id=source_id, limit=51)
    with pytest.raises(ValueError):
        ListSourceItemsQuery(source_id=source_id, offset=10_001)
    with pytest.raises(ValueError):
        ListSourceItemsQuery(source_id=source_id, search="x" * 121)

    normalized = ListSourceItemsQuery(
        source_id=source_id,
        search="  artificial intelligence  ",
    )
    assert normalized.search == "artificial intelligence"
