"""Tests for governance-before-I/O source connector application workflows."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from opportunity_agent.application.contracts.commands.check_source_connector_health import (
    CheckSourceConnectorHealthCommand,
)
from opportunity_agent.application.contracts.commands.discover_source_items import (
    DiscoverSourceItemsCommand,
)
from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryResult,
    ConnectorHealthResult,
    ConnectorPagination,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound, SourceUsageDenied
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.application.use_cases.source_connectors import (
    CheckSourceConnectorHealth,
    DiscoverSourceItems,
)
from opportunity_agent.connectors.static_source_connector_registry import (
    StaticSourceConnectorRegistry,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    UsageDecision,
    UsageDenialReason,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)


def registry_for(connector: FakeConnector) -> StaticSourceConnectorRegistry:
    """Build the same explicit source-to-adapter binding used by deployment bootstrap."""
    return StaticSourceConnectorRegistry((connector,))


class FakeConnector:
    connector_id = "rss-atom-feed-v1"
    access_method = SourceAccessMethod.PUBLIC_FEED
    content_type = "application/rss+xml"
    supports_keyword_discovery = False
    health_operation = SourceOperation.CHECK_HEALTH
    health_purpose = "source_health_monitoring"
    discovery_required_operations: tuple[SourceOperation, ...] = ()

    def __init__(self, source_id: EntityId) -> None:
        self.source_id = source_id
        self.health_calls = 0
        self.discovery_calls = 0
        self.health_result = ConnectorHealthResult(
            checked_at=NOW,
            content_type=self.content_type,
            bytes_received=120,
        )
        self.discovery_result = ConnectorDiscoveryResult(
            source_id=source_id,
            retrieved_at=NOW,
            content_type=self.content_type,
            bytes_received=120,
            items=(),
        )
        self.health_failure: SourceConnectorFailure | None = None
        self.discovery_failure: SourceConnectorFailure | None = None

    def discovery_cursor_key(self, request) -> str | None:
        return None

    async def check_health(self) -> ConnectorHealthResult:
        self.health_calls += 1
        if self.health_failure is not None:
            raise self.health_failure
        return self.health_result

    async def discover(self, request) -> ConnectorDiscoveryResult:
        self.discovery_calls += 1
        self.discovery_request = request
        if self.discovery_failure is not None:
            raise self.discovery_failure
        return self.discovery_result

    async def aclose(self) -> None:
        """Fake connector owns no external resources."""


class FakeEvaluator:
    def __init__(
        self,
        *,
        allowed: bool,
        reason: UsageDenialReason = UsageDenialReason.OPERATION_OUTSIDE_SCOPE,
        operational_status: OperationalStatus | None = None,
    ) -> None:
        self.allowed = allowed
        self.reason = reason
        self.operational_status = operational_status
        self.commands = []

    async def execute(self, command):
        self.commands.append(command)
        reason = None if self.allowed else self.reason
        status = None if self.allowed else self.operational_status
        return SimpleNamespace(decision=UsageDecision(self.allowed, reason, status))


class FakeOperationalRecorder:
    def __init__(self) -> None:
        self.commands = []

    async def execute(self, command):
        self.commands.append(command)
        return SimpleNamespace(state=command)


def make_item(source_id: EntityId, connector_id: str = "rss-atom-feed-v1") -> SourceItem:
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id=connector_id,
        original_url="https://feed.example/opportunities.xml",
        retrieved_at=NOW,
    )
    return SourceItem.create(
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="grant-001",
            canonical_url="https://feed.example/grants/001",
        ),
        provenance=provenance,
        content_fingerprint="a" * 64,
        title="Research grant",
        normalized_text="Funding for applied research.",
        content_type="application/rss+xml",
    )


@pytest.mark.asyncio
async def test_unconfigured_source_is_rejected_before_governance_or_network() -> None:
    connector = FakeConnector(new_entity_id())
    evaluator = FakeEvaluator(allowed=True)
    recorder = FakeOperationalRecorder()
    registry = StaticSourceConnectorRegistry()

    with pytest.raises(ApplicationResourceNotFound) as error:
        await CheckSourceConnectorHealth(registry, evaluator, recorder).execute(
            CheckSourceConnectorHealthCommand(connector.source_id)
        )

    assert error.value.resource == "source connector configuration"
    assert evaluator.commands == []
    assert connector.health_calls == 0
    assert recorder.commands == []


@pytest.mark.asyncio
async def test_health_check_works_without_existing_enabled_state_after_preflight() -> None:
    source_id = new_entity_id()
    connector = FakeConnector(source_id)
    evaluator = FakeEvaluator(allowed=True)
    recorder = FakeOperationalRecorder()

    result = await CheckSourceConnectorHealth(registry_for(connector), evaluator, recorder).execute(
        CheckSourceConnectorHealthCommand(source_id)
    )

    assert result.health == connector.health_result
    assert connector.health_calls == 1
    assert evaluator.commands[0].operation is SourceOperation.CHECK_HEALTH
    assert evaluator.commands[0].purpose == "source_health_monitoring"
    assert recorder.commands[0].operational_status is OperationalStatus.ENABLED


@pytest.mark.asyncio
async def test_health_check_denial_prevents_external_request() -> None:
    source_id = new_entity_id()
    connector = FakeConnector(source_id)
    evaluator = FakeEvaluator(allowed=False)
    recorder = FakeOperationalRecorder()

    with pytest.raises(SourceUsageDenied):
        await CheckSourceConnectorHealth(registry_for(connector), evaluator, recorder).execute(
            CheckSourceConnectorHealthCommand(source_id)
        )

    assert connector.health_calls == 0
    assert recorder.commands == []


@pytest.mark.asyncio
async def test_health_check_failure_persists_operational_outcome_then_reraises() -> None:
    source_id = new_entity_id()
    connector = FakeConnector(source_id)
    connector.health_failure = SourceConnectorFailure(
        code="FEED_RATE_LIMITED",
        operational_status=OperationalStatus.RATE_LIMITED,
    )
    recorder = FakeOperationalRecorder()

    with pytest.raises(SourceConnectorFailure, match="could not be completed"):
        await CheckSourceConnectorHealth(
            registry_for(connector), FakeEvaluator(allowed=True), recorder
        ).execute(CheckSourceConnectorHealthCommand(source_id))

    assert connector.health_calls == 1
    assert recorder.commands[0].operational_status is OperationalStatus.RATE_LIMITED
    assert "FEED_RATE_LIMITED" in recorder.commands[0].change_reason


@pytest.mark.asyncio
async def test_discovery_denial_prevents_network_and_persistence() -> None:
    source_id = new_entity_id()
    connector = FakeConnector(source_id)
    evaluator = FakeEvaluator(allowed=False)
    recorder = FakeOperationalRecorder()
    persistence = SimpleNamespace(execute=AsyncMock())

    with pytest.raises(SourceUsageDenied):
        await DiscoverSourceItems(
            registry_for(connector), evaluator, recorder, persistence
        ).execute(
            DiscoverSourceItemsCommand(
                source_id=source_id,
                purpose="opportunity_discovery",
            )
        )

    assert connector.discovery_calls == 0
    persistence.execute.assert_not_awaited()
    assert recorder.commands == []


@pytest.mark.asyncio
async def test_detail_permission_is_checked_before_any_discovery_network_call() -> None:
    source_id = new_entity_id()
    connector = FakeConnector(source_id)
    connector.discovery_required_operations = (SourceOperation.FETCH_DETAILS,)

    class DenyDetailEvaluator:
        def __init__(self) -> None:
            self.commands = []

        async def execute(self, command):
            self.commands.append(command)
            allowed = command.operation is SourceOperation.DISCOVER
            reason = None if allowed else UsageDenialReason.OPERATION_OUTSIDE_SCOPE
            return SimpleNamespace(decision=UsageDecision(allowed, reason))

    evaluator = DenyDetailEvaluator()
    recorder = FakeOperationalRecorder()
    persistence = SimpleNamespace(execute=AsyncMock())

    with pytest.raises(SourceUsageDenied):
        await DiscoverSourceItems(
            registry_for(connector), evaluator, recorder, persistence
        ).execute(
            DiscoverSourceItemsCommand(
                source_id=source_id,
                purpose="opportunity_discovery",
            )
        )

    assert [command.operation for command in evaluator.commands] == [
        SourceOperation.DISCOVER,
        SourceOperation.FETCH_DETAILS,
    ]
    assert connector.discovery_calls == 0
    persistence.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_discovery_denial_preserves_observed_operational_status() -> None:
    source_id = new_entity_id()
    connector = FakeConnector(source_id)
    evaluator = FakeEvaluator(
        allowed=False,
        reason=UsageDenialReason.SOURCE_NOT_OPERATIONAL,
        operational_status=OperationalStatus.RATE_LIMITED,
    )
    persistence = SimpleNamespace(execute=AsyncMock())

    with pytest.raises(SourceUsageDenied) as captured:
        await DiscoverSourceItems(
            registry_for(connector),
            evaluator,
            FakeOperationalRecorder(),
            persistence,
        ).execute(
            DiscoverSourceItemsCommand(
                source_id=source_id,
                purpose="identity_resolution_evidence_acquisition",
            )
        )

    assert captured.value.reason is UsageDenialReason.SOURCE_NOT_OPERATIONAL
    assert captured.value.operational_status is OperationalStatus.RATE_LIMITED
    assert connector.discovery_calls == 0
    persistence.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_discovery_preflights_then_persists_each_normalized_item() -> None:
    source_id = new_entity_id()
    cursor_scope_id = new_entity_id()
    connector = FakeConnector(source_id)
    item = make_item(source_id)
    connector.discovery_result = ConnectorDiscoveryResult(
        source_id=source_id,
        retrieved_at=NOW,
        content_type=connector.content_type,
        bytes_received=512,
        items=(item,),
    )
    evaluator = FakeEvaluator(allowed=True)
    recorder = FakeOperationalRecorder()
    persisted_marker = object()
    persistence = SimpleNamespace(execute=AsyncMock(return_value=persisted_marker))

    result = await DiscoverSourceItems(
        registry_for(connector), evaluator, recorder, persistence
    ).execute(
        DiscoverSourceItemsCommand(
            source_id=source_id,
            purpose="opportunity_discovery",
            limit=7,
            cursor_scope_id=cursor_scope_id,
        )
    )

    assert connector.discovery_calls == 1
    assert connector.discovery_request.limit == 7
    assert connector.discovery_request.cursor_scope_id == cursor_scope_id
    assert connector.discovery_request.query_id is None
    assert item.provenance.query_id is None
    assert evaluator.commands[0].operation is SourceOperation.DISCOVER
    assert persistence.execute.await_count == 1
    assert persistence.execute.await_args.args[0].source_item is item
    assert persistence.execute.await_args.args[0].purpose == "opportunity_discovery"
    assert result.persisted_items == (persisted_marker,)
    assert recorder.commands[0].operational_status is OperationalStatus.ENABLED


@pytest.mark.asyncio
async def test_discovery_rejects_foreign_source_items_before_storage() -> None:
    source_id = new_entity_id()
    connector = FakeConnector(source_id)
    foreign_item = make_item(new_entity_id())
    connector.discovery_result = ConnectorDiscoveryResult(
        source_id=source_id,
        retrieved_at=NOW,
        content_type=connector.content_type,
        bytes_received=512,
        items=(foreign_item,),
    )
    persistence = SimpleNamespace(execute=AsyncMock())
    recorder = FakeOperationalRecorder()

    with pytest.raises(InvariantViolation, match="different source"):
        await DiscoverSourceItems(
            registry_for(connector), FakeEvaluator(allowed=True), recorder, persistence
        ).execute(
            DiscoverSourceItemsCommand(
                source_id=source_id,
                purpose="opportunity_discovery",
            )
        )

    persistence.execute.assert_not_awaited()
    assert recorder.commands == []


@pytest.mark.asyncio
async def test_discovery_connector_failure_updates_operational_state() -> None:
    source_id = new_entity_id()
    connector = FakeConnector(source_id)
    connector.discovery_failure = SourceConnectorFailure(
        code="FEED_TRANSPORT_UNAVAILABLE",
        operational_status=OperationalStatus.UNAVAILABLE,
    )
    recorder = FakeOperationalRecorder()
    persistence = SimpleNamespace(execute=AsyncMock())

    with pytest.raises(SourceConnectorFailure):
        await DiscoverSourceItems(
            registry_for(connector), FakeEvaluator(allowed=True), recorder, persistence
        ).execute(
            DiscoverSourceItemsCommand(
                source_id=source_id,
                purpose="opportunity_discovery",
            )
        )

    assert connector.discovery_calls == 1
    assert recorder.commands[0].operational_status is OperationalStatus.UNAVAILABLE
    persistence.execute.assert_not_awaited()


@pytest.mark.parametrize("next_offset", [19, 20, 31, 101])
def test_connector_pagination_rejects_invalid_continuation_offsets(next_offset: int) -> None:
    """A continuation cannot repeat, skip page rows, or exceed the provider result count."""
    with pytest.raises(ValueError, match="continuing pagination cursor"):
        ConnectorPagination(
            query_fingerprint="a" * 64,
            expected_start_record_num=20,
            page_start_record_num=20,
            next_start_record_num=next_offset,
            total_results=100,
            page_size=10,
            page_fingerprint="b" * 64,
        )


def test_connector_pagination_allows_zero_as_the_end_of_pagination_sentinel() -> None:
    pagination = ConnectorPagination(
        query_fingerprint="a" * 64,
        expected_start_record_num=20,
        page_start_record_num=20,
        next_start_record_num=0,
        total_results=30,
        page_size=10,
        page_fingerprint="b" * 64,
    )

    assert pagination.next_start_record_num == 0
