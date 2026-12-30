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
    source = SourceAuthorization.register("Official public opportunities API").approve(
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

    async def list_current_by_sources(
        self,
        source_ids,
        *,
        limit: int,
        offset: int,
        search: str | None = None,
    ):
        self.calls.append(
            {
                "source_ids": source_ids,
                "limit": limit,
                "offset": offset,
                "search": search,
            }
        )
        return self.rows


class FakeUnitOfWork:
    def __init__(
        self,
        authorization: SourceAuthorizationRevision | tuple[SourceAuthorizationRevision, ...],
        rows: tuple[object, ...] = (),
    ) -> None:
        revisions = authorization if isinstance(authorization, tuple) else (authorization,)
        self.source_items = FakeSourceItemRepository(rows)
        self._authorizations = {
            revision.authorization.source_id: revision for revision in revisions
        }
        self.source_authorizations = SimpleNamespace(get_current=self._get_authorization)
        self.source_operational_states = SimpleNamespace(get_current=self._get_operational_state)

    async def _get_authorization(self, source_id):
        return self._authorizations.get(source_id)

    async def _get_operational_state(self, source_id):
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
        source_ids=(revision.authorization.source_id,),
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
            "source_ids": (revision.authorization.source_id,),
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
            ListSourceItemsQuery(source_ids=(revision.authorization.source_id,))
        )

    assert captured.value.reason.value == "OPERATION_OUTSIDE_SCOPE"
    assert unit_of_work.source_items.calls == []


def test_catalog_query_bounds_pagination_and_search_length() -> None:
    source_id = new_entity_id()

    with pytest.raises(ValueError):
        ListSourceItemsQuery(source_ids=(source_id,), limit=51)
    with pytest.raises(ValueError):
        ListSourceItemsQuery(source_ids=(source_id,), offset=10_001)
    with pytest.raises(ValueError):
        ListSourceItemsQuery(source_ids=(source_id,), search="x" * 121)

    normalized = ListSourceItemsQuery(
        source_ids=(source_id,),
        search="  artificial intelligence  ",
    )
    assert normalized.search == "artificial intelligence"


@pytest.mark.asyncio
async def test_catalog_excludes_sources_without_redistribution_permission() -> None:
    allowed = authorization_for(SourceOperation.REDISTRIBUTE_CONTENT)
    denied = authorization_for(SourceOperation.ANALYZE_CONTENT)
    unit_of_work = FakeUnitOfWork((allowed, denied), ("visible",))

    result = await ListSourceItems(unit_of_work).execute(
        ListSourceItemsQuery(
            source_ids=(allowed.authorization.source_id, denied.authorization.source_id),
            limit=10,
        )
    )

    assert result.items == ("visible",)
    assert unit_of_work.source_items.calls == [
        {
            "source_ids": (allowed.authorization.source_id,),
            "limit": 11,
            "offset": 0,
            "search": None,
        }
    ]


@pytest.mark.asyncio
async def test_catalog_denies_when_no_configured_source_allows_redistribution() -> None:
    first = authorization_for(SourceOperation.ANALYZE_CONTENT)
    second = authorization_for(SourceOperation.STORE_CONTENT)
    unit_of_work = FakeUnitOfWork((first, second))

    with pytest.raises(SourceUsageDenied):
        await ListSourceItems(unit_of_work).execute(
            ListSourceItemsQuery(
                source_ids=(first.authorization.source_id, second.authorization.source_id)
            )
        )

    assert unit_of_work.source_items.calls == []


def test_catalog_query_requires_unique_nonempty_source_ids() -> None:
    source_id = new_entity_id()
    with pytest.raises(ValueError):
        ListSourceItemsQuery(source_ids=())
    with pytest.raises(ValueError):
        ListSourceItemsQuery(source_ids=(source_id, source_id))


@pytest.mark.asyncio
async def test_catalog_includes_every_source_with_redistribution_approval() -> None:
    first = authorization_for(SourceOperation.REDISTRIBUTE_CONTENT)
    second = authorization_for(SourceOperation.REDISTRIBUTE_CONTENT)
    unit_of_work = FakeUnitOfWork((first, second), ("first", "second"))

    result = await ListSourceItems(unit_of_work).execute(
        ListSourceItemsQuery(
            source_ids=(first.authorization.source_id, second.authorization.source_id),
            limit=10,
        )
    )

    assert result.items == ("first", "second")
    assert unit_of_work.source_items.calls == [
        {
            "source_ids": (
                first.authorization.source_id,
                second.authorization.source_id,
            ),
            "limit": 11,
            "offset": 0,
            "search": None,
        }
    ]
