"""Tests for the application mapping of an authorized page snapshot to evidence."""

from datetime import UTC, datetime

from opportunity_agent.application.use_cases.page_verification import (
    inspect_official_opportunity_page,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.official_opportunity_page_fetcher import OfficialPageSnapshot


def test_page_snapshot_becomes_source_attributed_observation_not_authenticity_claim() -> None:
    source_id = new_entity_id()
    fetched_at = datetime(2026, 12, 24, 17, 0, tzinfo=UTC)
    snapshot = OfficialPageSnapshot(
        requested_url="https://funder.example/apply",
        final_url="https://funder.example/apply",
        status_code=200,
        content_type="text/html",
        fetched_at=fetched_at,
        title="Open call",
        description="Apply for the programme",
        visible_text="Applications are open.",
        links=(("Apply", "https://funder.example/form"),),
        bytes_received=512,
    )

    item = (
        inspect_official_opportunity_page.InspectOfficialOpportunityPage.source_item_from_snapshot(
            source_id=source_id,
            snapshot=snapshot,
        )
    )

    assert item.identity.source_id == source_id
    assert item.identity.canonical_url == snapshot.requested_url
    assert item.provenance.source_id == source_id
    assert item.provenance.connector_id == "official_opportunity_page_fetcher"
    assert item.provenance.original_url == snapshot.requested_url
    assert item.title == snapshot.title
    assert item.normalized_text == snapshot.visible_text
    assert item.content_fingerprint is not None
    assert "not independently certified" in item.completeness.limitations[0]


async def test_unapproved_destination_is_denied_before_fetcher_is_constructed() -> None:
    from collections.abc import Callable
    from types import SimpleNamespace
    from typing import Any, Self, cast

    import pytest

    from opportunity_agent.application.contracts.commands.inspect_official_opportunity_page import (
        InspectOfficialOpportunityPageCommand,
    )
    from opportunity_agent.application.errors.application_error import SourceUsageDenied
    from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
        CatalogUnitOfWork,
    )
    from opportunity_agent.application.use_cases.page_verification import (
        inspect_official_opportunity_page,
    )
    from opportunity_agent.application.use_cases.source_item_ingestion import (
        persist_normalized_source_item,
    )
    from opportunity_agent.domain.shared.identifiers import EntityId
    from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
        GovernanceStatus,
        OperationalStatus,
    )
    from opportunity_agent.integrations.official_opportunity_page_fetcher import (
        OfficialOpportunityPageFetcher,
    )

    source_id = new_entity_id()

    def allows(**_kwargs: Any) -> bool:
        return True

    authorization = SimpleNamespace(
        source_id=source_id,
        governance_status=GovernanceStatus.APPROVED,
        review_due_at=None,
        approved_scope=SimpleNamespace(allows=allows),
        approved_hosts=frozenset({"another.example"}),
    )
    revision = SimpleNamespace(authorization=authorization)

    async def get_authorization(_source_id: EntityId) -> Any:
        return revision

    async def get_operational_state(_source_id: EntityId) -> Any:
        return SimpleNamespace(status=OperationalStatus.ENABLED)

    class FakeUnitOfWork:
        source_authorizations = SimpleNamespace(get_current=get_authorization)
        source_operational_states = SimpleNamespace(get_current=get_operational_state)

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *_: Any) -> None:
            return None

        async def commit(self) -> None:
            return None

    fetcher_calls = 0

    def fetcher_factory(_hosts: tuple[str, ...]) -> OfficialOpportunityPageFetcher:
        nonlocal fetcher_calls
        fetcher_calls += 1
        raise AssertionError("Unauthorized page must never reach the fetcher.")

    use_case = inspect_official_opportunity_page.InspectOfficialOpportunityPage(
        unit_of_work=cast(CatalogUnitOfWork, FakeUnitOfWork()),
        persist_source_item=cast(persist_normalized_source_item.PersistNormalizedSourceItem, None),
        fetcher_factory=cast(
            Callable[[tuple[str, ...]], OfficialOpportunityPageFetcher], fetcher_factory
        ),
    )

    with pytest.raises(SourceUsageDenied, match="DESTINATION_HOST_NOT_APPROVED"):
        await use_case.execute(
            InspectOfficialOpportunityPageCommand(
                operator_source_id=source_id,
                page_url="https://unapproved.example/apply",
                purpose="opportunity_page_verification",
            )
        )

    assert fetcher_calls == 0
