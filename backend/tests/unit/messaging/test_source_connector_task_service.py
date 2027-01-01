"""Tests for background-task composition of already-governed application workflows."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.exc import (
    IntegrityError,
    InterfaceError,
    OperationalError,
)
from sqlalchemy.exc import TimeoutError as SqlAlchemyTimeoutError

from opportunity_agent.application.contracts.results import OpportunityProjectionOutcome
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    UsageDenialReason,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceAccessMethod,
)
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.messaging import source_connector_task_service as task_module
from opportunity_agent.messaging.source_connector_task_service import SourceConnectorTaskService


@pytest.fixture(autouse=True)
def stub_evidence_change_processing_for_unrelated_tests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep source-worker tests isolated unless they explicitly assert outbox processing."""

    class NoopEvidenceChangeWorkflow:
        def __init__(self, unit_of_work) -> None:
            self.unit_of_work = unit_of_work

        async def execute(self, command):
            return SimpleNamespace(processed_event_count=0, woken_case_count=0)

    monkeypatch.setattr(
        task_module,
        "ProcessMatchResolutionEvidenceChanges",
        NoopEvidenceChangeWorkflow,
    )


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (OperationalStatus.RATE_LIMITED, True),
        (OperationalStatus.UNAVAILABLE, True),
        (OperationalStatus.DEGRADED, False),
        (OperationalStatus.AUTH_REQUIRED, False),
        (OperationalStatus.DISABLED, False),
        (OperationalStatus.ENABLED, False),
    ],
)
def test_acquisition_retries_only_transient_connector_statuses(
    status: OperationalStatus,
    expected: bool,
) -> None:
    assert task_module._is_transient_acquisition_status(status) is expected


@pytest.mark.parametrize(
    ("reason", "status", "expected"),
    [
        (UsageDenialReason.SOURCE_NOT_OPERATIONAL, OperationalStatus.RATE_LIMITED, True),
        (UsageDenialReason.SOURCE_NOT_OPERATIONAL, OperationalStatus.UNAVAILABLE, True),
        (UsageDenialReason.SOURCE_NOT_OPERATIONAL, OperationalStatus.DEGRADED, True),
        (UsageDenialReason.SOURCE_NOT_OPERATIONAL, OperationalStatus.AUTH_REQUIRED, False),
        (UsageDenialReason.SOURCE_NOT_OPERATIONAL, OperationalStatus.DISABLED, False),
        (UsageDenialReason.SOURCE_NOT_OPERATIONAL, None, True),
        (UsageDenialReason.GOVERNANCE_NOT_APPROVED, None, False),
        (UsageDenialReason.APPROVED_SCOPE_MISSING, None, False),
        (UsageDenialReason.OPERATION_OUTSIDE_SCOPE, None, False),
    ],
)
def test_acquisition_retries_only_known_recoverable_operational_denials(
    reason: UsageDenialReason,
    status: OperationalStatus | None,
    expected: bool,
) -> None:
    assert task_module._is_transient_acquisition_denial(reason, status) is expected


@pytest.mark.parametrize(
    ("reason", "status", "expected"),
    [
        (
            UsageDenialReason.SOURCE_NOT_OPERATIONAL,
            OperationalStatus.RATE_LIMITED,
            "SOURCE_NOT_OPERATIONAL_RATE_LIMITED",
        ),
        (UsageDenialReason.SOURCE_NOT_OPERATIONAL, None, "SOURCE_NOT_OPERATIONAL_UNKNOWN"),
        (
            UsageDenialReason.GOVERNANCE_NOT_APPROVED,
            None,
            "GOVERNANCE_NOT_APPROVED",
        ),
    ],
)
def test_acquisition_usage_denial_audit_code_preserves_operational_state(
    reason: UsageDenialReason,
    status: OperationalStatus | None,
    expected: str,
) -> None:
    assert task_module._acquisition_usage_denial_error_code(reason, status) == expected


@pytest.mark.parametrize(
    "error",
    [
        OperationalError("query", {}, RuntimeError("connection lost")),
        InterfaceError("query", {}, RuntimeError("connection closed")),
        SqlAlchemyTimeoutError("connection pool timed out"),
    ],
)
def test_acquisition_retries_transient_persistence_errors(error: Exception) -> None:
    assert task_module._is_transient_acquisition_workflow_error(error)


def test_acquisition_does_not_retry_integrity_or_application_errors() -> None:
    assert not task_module._is_transient_acquisition_workflow_error(
        IntegrityError("query", {}, RuntimeError("constraint violation"))
    )
    assert not task_module._is_transient_acquisition_workflow_error(RuntimeError("bug"))


def make_source_item(
    source_id,
    external_item_id: str,
    *,
    connector_id: str = "grants-gov-api-v1",
) -> SourceItem:
    url = (
        f"https://feed.example/opportunities/{external_item_id}"
        if connector_id == "rss-atom-feed-v1"
        else (
            "https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/"
            f"opportunities/topic-details/{external_item_id}"
            if connector_id == "eu-funding-tenders-api-v1"
            else f"https://www.grants.gov/search-results-detail/{external_item_id}"
        )
    )
    now = datetime.now(UTC)
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id=connector_id,
        original_url=url,
        retrieved_at=now,
    )
    return SourceItem.create(
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id=external_item_id,
            canonical_url=url,
        ),
        provenance=provenance,
        content_fingerprint="a" * 64,
        title=f"Grant {external_item_id}",
        snippet='{"cost_sharing":false}',
        content_type=(
            "application/rss+xml" if connector_id == "rss-atom-feed-v1" else "application/json"
        ),
    )


@pytest.mark.asyncio
async def test_health_service_composes_governed_health_workflow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = new_entity_id()
    expected = object()

    class Connector:
        def discovery_cursor_key(self, request):
            return None

    class Registry:
        def get(self, requested_source_id):
            assert requested_source_id == source_id
            return Connector()

    registry = Registry()
    session_factory = Mock()
    captured = {}

    class Workflow:
        def __init__(self, received_registry, evaluator, recorder) -> None:
            captured["registry"] = received_registry
            captured["evaluator"] = evaluator
            captured["recorder"] = recorder

        async def execute(self, command):
            captured["command"] = command
            return expected

    monkeypatch.setattr(task_module, "CheckSourceConnectorHealth", Workflow)
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda uow: "evaluator")
    monkeypatch.setattr(task_module, "RecordSourceOperationalStatus", lambda uow: "recorder")

    service = SourceConnectorTaskService(registry, session_factory)
    result = await service.check_health(source_id)

    assert result is expected
    assert captured["registry"] is registry
    assert captured["evaluator"] == "evaluator"
    assert captured["recorder"] == "recorder"
    assert captured["command"].source_id == source_id
    session_factory.assert_not_called()


@pytest.mark.asyncio
async def test_discovery_service_composes_discovery_and_per_item_persistence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = new_entity_id()
    job_id = new_entity_id()
    expected = SimpleNamespace(discovery=SimpleNamespace(pagination=None))

    class Connector:
        connector_id = "rss-feed-v1"

        def discovery_cursor_key(self, request):
            return None

    class Registry:
        def get(self, requested_source_id):
            assert requested_source_id == source_id
            return Connector()

    registry = Registry()
    session_factory = Mock()
    captured = {}

    class Workflow:
        def __init__(self, received_registry, evaluator, recorder, persistence) -> None:
            captured["registry"] = received_registry
            captured["evaluator"] = evaluator
            captured["recorder"] = recorder
            captured["persistence"] = persistence

        async def execute(self, command):
            captured["command"] = command
            return expected

    monkeypatch.setattr(task_module, "DiscoverSourceItems", Workflow)
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda uow: "evaluator")
    monkeypatch.setattr(task_module, "RecordSourceOperationalStatus", lambda uow: "recorder")
    monkeypatch.setattr(task_module, "PersistNormalizedSourceItem", lambda uow: "persistence")

    service = SourceConnectorTaskService(registry, session_factory)
    result = await service.discover(
        source_id=source_id,
        purpose="opportunity_discovery",
        job_id=job_id,
        limit=17,
    )

    assert result is expected
    assert captured["registry"] is registry
    assert captured["persistence"] == "persistence"
    assert captured["command"].source_id == source_id
    assert captured["command"].job_id == job_id
    assert captured["command"].limit == 17
    session_factory.assert_not_called()


@pytest.mark.asyncio
async def test_discovery_service_resumes_and_advances_persisted_grants_gov_cursor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from opportunity_agent.application.contracts.connectors.source_connector import (
        ConnectorPagination,
    )
    from opportunity_agent.application.contracts.source_discovery_cursor import (
        SourceDiscoveryCursor,
    )

    source_id = new_entity_id()
    job_id = new_entity_id()
    query_fingerprint = "a" * 64
    previous_page_fingerprint = "b" * 64
    updated_at = datetime.now(UTC)
    existing = SourceDiscoveryCursor(
        source_id=source_id,
        query_fingerprint=query_fingerprint,
        next_start_record_num=20,
        total_results=804,
        last_page_start_record_num=10,
        last_page_size=10,
        last_page_fingerprint=previous_page_fingerprint,
        updated_at=updated_at,
    )
    pagination = ConnectorPagination(
        query_fingerprint=query_fingerprint,
        expected_start_record_num=20,
        page_start_record_num=20,
        next_start_record_num=30,
        total_results=804,
        page_size=10,
        page_fingerprint="c" * 64,
    )
    expected = SimpleNamespace(discovery=SimpleNamespace(pagination=pagination))
    captured = {}

    class Connector:
        connector_id = "rss-feed-v1"

        def discovery_cursor_key(self, request):
            assert request.keyword is None
            return query_fingerprint

    class Registry:
        def get(self, requested_source_id):
            assert requested_source_id == source_id
            return Connector()

    class CursorRepository:
        async def get_current(self, received_source_id, received_key):
            assert received_source_id == source_id
            assert received_key == query_fingerprint
            return existing

        async def advance(self, cursor, *, expected_start_record_num, expected_cursor_token=None):
            captured["advanced_cursor"] = cursor
            captured["expected_offset"] = expected_start_record_num

    class UnitOfWork:
        def __init__(self):
            self.source_discovery_cursors = CursorRepository()
            self.commit = AsyncMock()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    created_uows = []

    def make_uow(_session_factory):
        uow = UnitOfWork()
        created_uows.append(uow)
        return uow

    class Workflow:
        def __init__(self, received_registry, evaluator, recorder, persistence):
            captured["registry"] = received_registry

        async def execute(self, command):
            captured["command"] = command
            return expected

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", make_uow)
    monkeypatch.setattr(task_module, "DiscoverSourceItems", Workflow)
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda uow: "evaluator")
    monkeypatch.setattr(task_module, "RecordSourceOperationalStatus", lambda uow: "recorder")
    monkeypatch.setattr(task_module, "PersistNormalizedSourceItem", lambda uow: "persistence")

    result = await SourceConnectorTaskService(Registry(), Mock()).discover(
        source_id=source_id,
        purpose="opportunity_discovery",
        job_id=job_id,
        limit=10,
    )

    assert result is expected
    assert captured["command"].start_record_num == 20
    assert captured["command"].previous_page_fingerprint == previous_page_fingerprint
    assert captured["expected_offset"] == 20
    saved = captured["advanced_cursor"]
    assert saved.next_start_record_num == 30
    assert saved.total_results == 804
    assert saved.last_page_start_record_num == 20
    assert saved.last_page_size == 10
    assert saved.last_page_fingerprint == "c" * 64
    assert created_uows[0].commit.assert_not_awaited() is None
    created_uows[2].commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_discovery_starts_a_fresh_scan_after_terminal_cursor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from opportunity_agent.application.contracts.source_discovery_cursor import (
        SourceDiscoveryCursor,
    )

    source_id = new_entity_id()
    query_fingerprint = "7" * 64
    terminal_cursor = SourceDiscoveryCursor(
        source_id=source_id,
        query_fingerprint=query_fingerprint,
        next_start_record_num=0,
        total_results=1,
        last_page_start_record_num=0,
        last_page_size=1,
        last_page_fingerprint="8" * 64,
        updated_at=datetime.now(UTC),
    )
    captured = {}

    class Connector:
        connector_id = "rss-atom-feed-v1"

        def discovery_cursor_key(self, request):
            return query_fingerprint

    class Registry:
        def get(self, requested_source_id):
            assert requested_source_id == source_id
            return Connector()

    class CursorRepository:
        async def get_current(self, requested_source_id, requested_fingerprint):
            assert requested_source_id == source_id
            assert requested_fingerprint == query_fingerprint
            return terminal_cursor

    class UnitOfWork:
        source_discovery_cursors = CursorRepository()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    class Workflow:
        def __init__(self, *args) -> None:
            pass

        async def execute(self, command):
            captured["command"] = command
            return SimpleNamespace(
                discovery=SimpleNamespace(pagination=None),
                persisted_items=(),
            )

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", lambda factory: UnitOfWork())
    monkeypatch.setattr(task_module, "DiscoverSourceItems", Workflow)
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda uow: "evaluator")
    monkeypatch.setattr(task_module, "RecordSourceOperationalStatus", lambda uow: "recorder")
    monkeypatch.setattr(task_module, "PersistNormalizedSourceItem", lambda uow: "persistence")

    await SourceConnectorTaskService(Registry(), Mock()).discover(
        source_id=source_id,
        purpose="opportunity_discovery",
        job_id=new_entity_id(),
        limit=10,
    )

    assert captured["command"].start_record_num == 0
    assert captured["command"].previous_page_fingerprint is None


@pytest.mark.asyncio
async def test_discovery_extracts_assertions_for_each_persisted_grants_gov_item(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = new_entity_id()
    job_id = new_entity_id()
    items = (
        make_source_item(source_id, "grant-001"),
        make_source_item(source_id, "grant-002"),
    )
    expected = SimpleNamespace(
        discovery=SimpleNamespace(pagination=None),
        persisted_items=tuple(SimpleNamespace(source_item=item) for item in items),
    )
    captured: dict[str, object] = {}
    extraction_commands: list[object] = []

    class Connector:
        connector_id = "grants-gov-api-v1"
        access_method = SourceAccessMethod.OFFICIAL_API
        content_type = "application/json"

        def discovery_cursor_key(self, request):
            return None

    class Registry:
        def get(self, requested_source_id):
            assert requested_source_id == source_id
            return Connector()

    class DiscoveryWorkflow:
        def __init__(self, received_registry, evaluator, recorder, persistence) -> None:
            captured["discovery_registry"] = received_registry

        async def execute(self, command):
            captured["discovery_command"] = command
            return expected

    class Extractor:
        analyzer_version = "grants-gov-structured-metadata-v1"
        prompt_version = "not_applicable_deterministic_extractor"
        schema_version = "grants-gov-assertions-v1"

    class ExtractionWorkflow:
        def __init__(self, *, extractor, evaluate_source_usage, unit_of_work) -> None:
            captured["extractor"] = extractor
            captured["usage_evaluator"] = evaluate_source_usage
            captured["assertion_uow"] = unit_of_work

        async def execute(self, command):
            extraction_commands.append(command)
            return SimpleNamespace(
                assessments=(),
                persisted=True,
                analyzer_version="grants-gov-structured-metadata-v1",
            )

    projection_commands: list[object] = []

    class ProjectionWorkflow:
        def __init__(
            self,
            *,
            source_assertion_unit_of_work,
            catalog_unit_of_work,
            analyzer_version,
            prompt_version,
            schema_version,
        ) -> None:
            captured["projection_assertion_uow"] = source_assertion_unit_of_work
            captured["projection_catalog_uow"] = catalog_unit_of_work
            captured["projection_versions"] = (
                analyzer_version,
                prompt_version,
                schema_version,
            )

        async def execute(self, command):
            projection_commands.append(command)
            return SimpleNamespace(
                outcome=OpportunityProjectionOutcome.CREATED,
                opportunity=None,
                candidates=(),
                reason=None,
            )

    monkeypatch.setattr(task_module, "DiscoverSourceItems", DiscoveryWorkflow)
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda uow: "usage-evaluator")
    monkeypatch.setattr(task_module, "RecordSourceOperationalStatus", lambda uow: "recorder")
    monkeypatch.setattr(task_module, "PersistNormalizedSourceItem", lambda uow: "persistence")
    monkeypatch.setattr(task_module, "GrantsGovMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "RssOpportunityMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "ExtractSourceItemAssertions", ExtractionWorkflow)
    monkeypatch.setattr(task_module, "ProjectSourceItemOpportunity", ProjectionWorkflow)
    monkeypatch.setattr(
        task_module,
        "SqlAlchemySourceAssertionUnitOfWork",
        lambda session_factory: "assertion-unit-of-work",
    )

    session_factory = Mock()
    result = await SourceConnectorTaskService(Registry(), session_factory).discover(
        source_id=source_id,
        purpose="opportunity_discovery",
        job_id=job_id,
        limit=10,
    )

    assert result is expected
    assert len(extraction_commands) == 2
    assert [command.source_item.source_item_id for command in extraction_commands] == [
        item.source_item_id for item in items
    ]
    assert len(projection_commands) == 2
    assert [command.source_item.source_item_id for command in projection_commands] == [
        item.source_item_id for item in items
    ]
    assert captured["projection_assertion_uow"] == "assertion-unit-of-work"
    assert captured["projection_versions"] == (
        "grants-gov-structured-metadata-v1",
        "not_applicable_deterministic_extractor",
        "grants-gov-assertions-v1",
    )
    for command in extraction_commands:
        assert command.access_method is SourceAccessMethod.OFFICIAL_API
        assert command.content_type == "application/json"
        assert command.purpose == "opportunity_discovery"
    assert captured["extractor"].__class__ is Extractor
    assert captured["usage_evaluator"] == "usage-evaluator"
    assert captured["assertion_uow"] == "assertion-unit-of-work"
    session_factory.assert_not_called()


@pytest.mark.asyncio
async def test_grants_gov_cursor_is_not_advanced_when_assertion_extraction_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = new_entity_id()
    job_id = new_entity_id()
    query_fingerprint = "c" * 64
    item = make_source_item(source_id, "grant-retry-required")
    pagination = SimpleNamespace(
        query_fingerprint=query_fingerprint,
        expected_start_record_num=0,
        page_start_record_num=0,
        next_start_record_num=10,
        total_results=10,
        page_size=10,
        page_fingerprint="d" * 64,
    )
    expected = SimpleNamespace(
        discovery=SimpleNamespace(pagination=pagination),
        persisted_items=(SimpleNamespace(source_item=item),),
    )
    created_uows = []

    class Connector:
        connector_id = "grants-gov-api-v1"
        access_method = SourceAccessMethod.OFFICIAL_API
        content_type = "application/json"

        def discovery_cursor_key(self, request):
            return query_fingerprint

    class Registry:
        def get(self, source_id):
            return Connector()

    class CursorRepository:
        def __init__(self) -> None:
            self.advance = AsyncMock()

        async def get_current(self, source_id, query_key):
            assert source_id == source_id_value
            assert query_key == query_fingerprint
            return None

    source_id_value = source_id

    class UnitOfWork:
        def __init__(self) -> None:
            self.source_discovery_cursors = CursorRepository()
            self.commit = AsyncMock()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    def make_uow(session_factory):
        uow = UnitOfWork()
        created_uows.append(uow)
        return uow

    class DiscoveryWorkflow:
        def __init__(self, *args) -> None:
            pass

        async def execute(self, command):
            return expected

    class Extractor:
        analyzer_version = "grants-gov-structured-metadata-v1"
        prompt_version = "not_applicable_deterministic_extractor"
        schema_version = "grants-gov-assertions-v1"

    class ExtractionWorkflow:
        def __init__(self, **kwargs) -> None:
            pass

        async def execute(self, command):
            raise RuntimeError("simulated assertion extraction failure")

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", make_uow)
    monkeypatch.setattr(task_module, "DiscoverSourceItems", DiscoveryWorkflow)
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda uow: "evaluator")
    monkeypatch.setattr(task_module, "RecordSourceOperationalStatus", lambda uow: "recorder")
    monkeypatch.setattr(task_module, "PersistNormalizedSourceItem", lambda uow: "persistence")
    monkeypatch.setattr(task_module, "GrantsGovMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "EUFundingTendersMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "ExtractSourceItemAssertions", ExtractionWorkflow)
    monkeypatch.setattr(
        task_module,
        "SqlAlchemySourceAssertionUnitOfWork",
        lambda session_factory: "assertion-uow",
    )

    with pytest.raises(RuntimeError, match="simulated assertion extraction failure"):
        await SourceConnectorTaskService(Registry(), Mock()).discover(
            source_id=source_id,
            purpose="opportunity_discovery",
            job_id=job_id,
            limit=10,
        )

    assert len(created_uows) == 4
    for uow in created_uows:
        uow.source_discovery_cursors.advance.assert_not_awaited()
    created_uows[0].commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_grants_gov_cursor_is_not_advanced_when_canonical_projection_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = new_entity_id()
    job_id = new_entity_id()
    query_fingerprint = "e" * 64
    item = make_source_item(source_id, "grant-projection-retry-required")
    pagination = SimpleNamespace(
        query_fingerprint=query_fingerprint,
        expected_start_record_num=0,
        page_start_record_num=0,
        next_start_record_num=10,
        total_results=10,
        page_size=10,
        page_fingerprint="f" * 64,
    )
    expected = SimpleNamespace(
        discovery=SimpleNamespace(pagination=pagination),
        persisted_items=(SimpleNamespace(source_item=item),),
    )
    created_uows = []

    class Connector:
        connector_id = "grants-gov-api-v1"
        access_method = SourceAccessMethod.OFFICIAL_API
        content_type = "application/json"

        def discovery_cursor_key(self, request):
            return query_fingerprint

    class Registry:
        def get(self, requested_source_id):
            assert requested_source_id == source_id
            return Connector()

    class CursorRepository:
        def __init__(self) -> None:
            self.advance = AsyncMock()

        async def get_current(self, requested_source_id, query_key):
            assert requested_source_id == source_id
            assert query_key == query_fingerprint
            return None

    class UnitOfWork:
        def __init__(self) -> None:
            self.source_discovery_cursors = CursorRepository()
            self.commit = AsyncMock()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    def make_uow(session_factory):
        uow = UnitOfWork()
        created_uows.append(uow)
        return uow

    class DiscoveryWorkflow:
        def __init__(self, *args) -> None:
            pass

        async def execute(self, command):
            return expected

    class Extractor:
        analyzer_version = "grants-gov-structured-metadata-v1"
        prompt_version = "not_applicable_deterministic_extractor"
        schema_version = "grants-gov-assertions-v1"

    class ExtractionWorkflow:
        def __init__(self, **kwargs) -> None:
            pass

        async def execute(self, command):
            return SimpleNamespace(
                assessments=(),
                persisted=True,
                analyzer_version=Extractor.analyzer_version,
            )

    class ProjectionWorkflow:
        def __init__(self, **kwargs) -> None:
            pass

        async def execute(self, command):
            raise RuntimeError("simulated canonical projection failure")

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", make_uow)
    monkeypatch.setattr(task_module, "DiscoverSourceItems", DiscoveryWorkflow)
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda uow: "evaluator")
    monkeypatch.setattr(task_module, "RecordSourceOperationalStatus", lambda uow: "recorder")
    monkeypatch.setattr(task_module, "PersistNormalizedSourceItem", lambda uow: "persistence")
    monkeypatch.setattr(task_module, "GrantsGovMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "EUFundingTendersMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "ExtractSourceItemAssertions", ExtractionWorkflow)
    monkeypatch.setattr(task_module, "ProjectSourceItemOpportunity", ProjectionWorkflow)
    monkeypatch.setattr(
        task_module,
        "SqlAlchemySourceAssertionUnitOfWork",
        lambda session_factory: "assertion-uow",
    )

    with pytest.raises(RuntimeError, match="simulated canonical projection failure"):
        await SourceConnectorTaskService(Registry(), Mock()).discover(
            source_id=source_id,
            purpose="opportunity_discovery",
            job_id=job_id,
            limit=10,
        )

    assert created_uows
    for uow in created_uows:
        uow.source_discovery_cursors.advance.assert_not_awaited()
    for uow in created_uows:
        uow.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    (
        "connector_id",
        "access_method",
        "content_type",
        "requested_by",
        "evaluation_status",
        "suggested_outcome_value",
    ),
    [
        (
            "grants-gov-api-v1",
            SourceAccessMethod.OFFICIAL_API,
            "application/json",
            "grants-gov-identity-policy-v1",
            "decisive_same",
            "same_opportunity",
        ),
        (
            "rss-atom-feed-v1",
            SourceAccessMethod.PUBLIC_FEED,
            "application/rss+xml",
            "rss-opportunity-identity-policy-v1",
            "decisive_same",
            "same_opportunity",
        ),
        (
            "grants-gov-api-v1",
            SourceAccessMethod.OFFICIAL_API,
            "application/json",
            "grants-gov-identity-policy-v1",
            "internal_conflict",
            "uncertain_match",
        ),
        (
            "rss-atom-feed-v1",
            SourceAccessMethod.PUBLIC_FEED,
            "application/rss+xml",
            "rss-opportunity-identity-policy-v1",
            "internal_conflict",
            "uncertain_match",
        ),
        (
            "eu-funding-tenders-api-v1",
            SourceAccessMethod.OFFICIAL_API,
            "application/json",
            "eu-funding-tenders-identity-policy-v1",
            "decisive_same",
            "same_opportunity",
        ),
        (
            "eu-funding-tenders-api-v1",
            SourceAccessMethod.OFFICIAL_API,
            "application/json",
            "eu-funding-tenders-identity-policy-v1",
            "internal_conflict",
            "uncertain_match",
        ),
    ],
)
async def test_source_worker_generates_match_candidates_after_successful_projection(
    monkeypatch: pytest.MonkeyPatch,
    connector_id: str,
    access_method: SourceAccessMethod,
    content_type: str,
    requested_by: str,
    evaluation_status: str,
    suggested_outcome_value: str,
) -> None:
    from opportunity_agent.application.contracts.results import OpportunityProjectionOutcome
    from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
        CanonicalOpportunity,
    )

    source_id = new_entity_id()
    source_item = make_source_item(
        source_id,
        "candidate-123",
        connector_id=connector_id,
    )
    now = datetime.now(UTC)
    opportunity = CanonicalOpportunity.create(
        title="Grant candidate-123",
        category="FELLOWSHIP",
        source_item_ids=frozenset({source_item.source_item_id}),
        at=now,
        organizer="Example Foundation",
    )
    candidate = SimpleNamespace(
        opportunity_id=new_entity_id(),
        retrieval_score=0.91,
    )
    captured = {}

    class Extractor:
        analyzer_version = "grants-gov-metadata-v1"
        prompt_version = "metadata-prompt-v1"
        schema_version = "metadata-schema-v1"

    class ExtractionWorkflow:
        def __init__(self, **kwargs):
            captured["extraction_workflow"] = kwargs

        async def execute(self, command):
            captured["extraction_command"] = command
            return SimpleNamespace(
                analyzer_version="grants-gov-metadata-v1",
                assessments=(),
                persisted=True,
            )

    class ProjectionWorkflow:
        def __init__(self, **kwargs):
            captured["projection_workflow"] = kwargs

        async def execute(self, command):
            captured["projection_command"] = command
            return SimpleNamespace(
                outcome=OpportunityProjectionOutcome.CREATED,
                opportunity=opportunity,
                candidates=(),
                reason=None,
            )

    class CandidateWorkflow:
        def __init__(self, unit_of_work):
            captured["matching_uow"] = unit_of_work

        async def execute(self, command):
            captured["candidate_command"] = command
            return SimpleNamespace(
                candidates=(candidate,),
                created_count=1,
                already_recorded_count=0,
            )

    class EvaluationWorkflow:
        def __init__(self, **kwargs):
            captured["evaluation_workflow"] = kwargs

        async def execute(self, command):
            captured["evaluation_command"] = command
            return SimpleNamespace(
                status=SimpleNamespace(value=evaluation_status),
                suggested_outcome=task_module.MatchOutcome(suggested_outcome_value),
                basis=("explicit-assertion-basis",),
                rationale="The same trusted official identifier is asserted.",
            )

    class EvaluationRecordWorkflow:
        def __init__(self, unit_of_work):
            captured["evaluation_record_uow"] = unit_of_work

        async def execute(self, command):
            captured["record_evaluation_command"] = command
            return SimpleNamespace(already_recorded=False, evaluation=command.evaluation)

    class ResolutionCaseWorkflow:
        def __init__(self, unit_of_work):
            captured.setdefault("resolution_case_uows", []).append(unit_of_work)

        async def execute(self, command):
            captured.setdefault("resolution_case_commands", []).append(command)
            return SimpleNamespace(case=object())

    class DecisionWorkflow:
        def __init__(self, unit_of_work):
            captured.setdefault("decision_uows", []).append(unit_of_work)

        async def execute(self, command):
            captured["decision_command"] = command
            return SimpleNamespace(already_recorded=False)

    class EvidenceChangeWorkflow:
        def __init__(self, unit_of_work):
            captured["evidence_change_uow"] = unit_of_work

        async def execute(self, command):
            captured["evidence_change_command"] = command
            return SimpleNamespace(processed_event_count=2, woken_case_count=3)

    class ReadyCaseReevaluationWorkflow:
        def __init__(self, **kwargs):
            captured["ready_case_reevaluation_workflow"] = kwargs

        async def execute(self, command):
            captured["ready_case_reevaluation_command"] = command
            return SimpleNamespace(
                ready_case_count=0,
                processed_case_count=0,
                resolved_case_count=0,
                superseded_case_count=0,
                waiting_case_count=0,
                blocked_decision_count=0,
                ambiguous_source_case_count=0,
            )

    monkeypatch.setattr(task_module, "GrantsGovMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "EUFundingTendersMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "ExtractSourceItemAssertions", ExtractionWorkflow)
    monkeypatch.setattr(task_module, "ProjectSourceItemOpportunity", ProjectionWorkflow)
    monkeypatch.setattr(task_module, "GenerateOpportunityMatchCandidates", CandidateWorkflow)
    monkeypatch.setattr(task_module, "EvaluateOpportunityMatchCandidate", EvaluationWorkflow)
    monkeypatch.setattr(
        task_module,
        "RecordOpportunityMatchEvaluation",
        EvaluationRecordWorkflow,
    )
    monkeypatch.setattr(
        task_module,
        "SynchronizeOpportunityMatchResolutionCase",
        ResolutionCaseWorkflow,
    )
    monkeypatch.setattr(task_module, "RecordOpportunityMatchDecision", DecisionWorkflow)
    monkeypatch.setattr(
        task_module,
        "ProcessMatchResolutionEvidenceChanges",
        EvidenceChangeWorkflow,
    )
    monkeypatch.setattr(
        task_module,
        "ReevaluateReadyMatchResolutionCases",
        ReadyCaseReevaluationWorkflow,
    )
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda unit_of_work: "evaluator")
    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", lambda factory: "catalog-uow")
    monkeypatch.setattr(
        task_module,
        "SqlAlchemySourceAssertionUnitOfWork",
        lambda factory: "assertion-uow",
    )
    monkeypatch.setattr(
        task_module,
        "SqlAlchemyMatchingUnitOfWork",
        lambda factory: "matching-uow",
    )

    connector = SimpleNamespace(
        connector_id=connector_id,
        access_method=access_method,
        content_type=content_type,
    )
    result = SimpleNamespace(persisted_items=(SimpleNamespace(source_item=source_item),))
    await SourceConnectorTaskService(Mock(), Mock())._extract_source_item_assertions(
        connector=connector,
        result=result,
        purpose="opportunity_discovery",
    )

    assert captured["matching_uow"] == "matching-uow"
    assert captured["evidence_change_uow"] == "matching-uow"
    assert captured["evidence_change_command"].limit == 50
    assert captured["ready_case_reevaluation_command"].limit == 50
    assert "matching_unit_of_work_factory" in captured["ready_case_reevaluation_workflow"]
    assert "catalog_unit_of_work_factory" in captured["ready_case_reevaluation_workflow"]
    assert "evaluator_factory" in captured["ready_case_reevaluation_workflow"]
    command = captured["candidate_command"]
    assert command.source_item_id == source_item.source_item_id
    assert command.source_item_version == source_item.version
    assert command.source_opportunity is opportunity
    evaluation_command = captured["evaluation_command"]
    assert evaluation_command.source_opportunity is opportunity
    assert evaluation_command.candidate is candidate
    record_evaluation_command = captured["record_evaluation_command"]
    assert record_evaluation_command.evaluation.status.value == evaluation_status
    assert record_evaluation_command.evaluation.suggested_outcome is (
        task_module.MatchOutcome(suggested_outcome_value)
    )
    assert len(captured["resolution_case_commands"]) == 1
    resolution_command = captured["resolution_case_commands"][0]
    assert resolution_command.evaluation is record_evaluation_command.evaluation
    assert resolution_command.occurred_at is captured["record_evaluation_command"].evaluated_at
    assert captured["resolution_case_uows"] == ["matching-uow"]

    if suggested_outcome_value in {"same_opportunity", "distinct_opportunity"}:
        decision_command = captured["decision_command"]
        assert decision_command.opportunity_a_id == opportunity.opportunity_id
        assert decision_command.opportunity_b_id == candidate.opportunity_id
        assert decision_command.outcome is task_module.MatchOutcome(suggested_outcome_value)
        assert decision_command.basis == ("explicit-assertion-basis",)
        assert decision_command.authority is task_module.DecisionAuthority.DETERMINISTIC_POLICY
        assert decision_command.requested_by == requested_by
        assert decision_command.similarity_score == 0.91
        assert captured["decision_uows"] == ["matching-uow"]
    else:
        assert "decision_command" not in captured
    assert set(captured["evaluation_workflow"]["assertion_extractors"]) == {
        "edx-course-catalog-api-v1",
        "grants-gov-api-v1",
        "grants-watch-funding-api-v2",
        "the-stack-public-jobs-api-v1",
        "world-bank-procurement-notice-api-v1",
        "ted-public-notices-search-api-v3",
        "eu-funding-tenders-api-v1",
        "rss-atom-feed-v1",
        "jubajobs-jobs-rss-v1",
        "jubajobs-tenders-rss-v1",
        "jubajobs-opportunities-rss-v1",
        "leboursier-catalogue-web-v1",
        "opportunities-for-africans-rss-v1",
        "himalayas-remote-jobs-public-api-v1",
    }


@pytest.mark.asyncio
async def test_generic_source_assertion_pipeline_supports_rss_atom_items(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = new_entity_id()
    retrieved_at = datetime.now(UTC)
    article_url = "https://opportunitydesk.org/example-opportunity/"
    source_item = SourceItem.create(
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="rss-entry-001",
            canonical_url=article_url,
        ),
        provenance=SourceProvenance(
            source_id=source_id,
            connector_id="rss-atom-feed-v1",
            original_url="https://opportunitydesk.org/feed/",
            retrieved_at=retrieved_at,
        ),
        content_fingerprint="a" * 64,
        title="African Research Fellowship 2027",
        snippet="Application deadline: 31 January 2027.",
        normalized_text="Application deadline: 31 January 2027.",
        content_type="application/rss+xml",
    )
    captured: dict[str, object] = {}

    class Extractor:
        analyzer_version = "rss-labelled-metadata-v1"
        prompt_version = "not_applicable_deterministic_extractor"
        schema_version = "rss-opportunity-assertions-v1"

    class ExtractionWorkflow:
        def __init__(self, *, extractor, evaluate_source_usage, unit_of_work) -> None:
            captured["extractor"] = extractor
            captured["evaluate_source_usage"] = evaluate_source_usage
            captured["assertion_uow"] = unit_of_work

        async def execute(self, command):
            captured["extraction_command"] = command
            return SimpleNamespace(
                assessments=(),
                persisted=True,
                analyzer_version=Extractor.analyzer_version,
            )

    class ProjectionWorkflow:
        def __init__(self, **kwargs) -> None:
            captured["projection_kwargs"] = kwargs

        async def execute(self, command):
            captured["projection_command"] = command
            return SimpleNamespace(
                outcome=OpportunityProjectionOutcome.INSUFFICIENT_EXPLICIT_DATA,
                opportunity=None,
                candidates=(),
                reason="rss_title_does_not_identify_an_opportunity_type",
            )

    monkeypatch.setattr(task_module, "RssOpportunityMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "ExtractSourceItemAssertions", ExtractionWorkflow)
    monkeypatch.setattr(task_module, "ProjectSourceItemOpportunity", ProjectionWorkflow)
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda unit_of_work: "usage-evaluator")
    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", lambda factory: "catalog-uow")
    monkeypatch.setattr(
        task_module,
        "SqlAlchemySourceAssertionUnitOfWork",
        lambda factory: "assertion-uow",
    )

    connector = SimpleNamespace(
        connector_id="rss-atom-feed-v1",
        access_method=SourceAccessMethod.PUBLIC_FEED,
        content_type="application/rss+xml",
    )
    result = SimpleNamespace(persisted_items=(SimpleNamespace(source_item=source_item),))
    await SourceConnectorTaskService(Mock(), Mock())._extract_source_item_assertions(
        connector=connector,
        result=result,
        purpose="opportunity_discovery",
    )

    assert captured["extractor"].__class__ is Extractor
    assert captured["evaluate_source_usage"] == "usage-evaluator"
    assert captured["assertion_uow"] == "assertion-uow"
    extraction_command = captured["extraction_command"]
    assert extraction_command.source_item is source_item
    assert extraction_command.access_method is SourceAccessMethod.PUBLIC_FEED
    assert extraction_command.content_type == "application/rss+xml"
    assert extraction_command.purpose == "opportunity_discovery"
    assert captured["projection_kwargs"]["analyzer_version"] == Extractor.analyzer_version
    assert captured["projection_kwargs"]["schema_version"] == Extractor.schema_version
    assert captured["projection_command"].source_item is source_item


@pytest.mark.asyncio
async def test_page_inspection_persists_unconfirmed_status_and_exact_page_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from opportunity_agent.domain.opportunities.entities.page_verification import (
        PageInspectionStatus,
    )

    discovery_source_id = new_entity_id()
    operator_source_id = new_entity_id()
    opportunity_id = new_entity_id()
    source_item_id = new_entity_id()
    page_source_item_id = new_entity_id()
    revision = SimpleNamespace(authorization=SimpleNamespace(source_id=operator_source_id))
    repository = SimpleNamespace(find_current_approved_by_host=AsyncMock(return_value=(revision,)))
    unit_of_work = SimpleNamespace(
        source_authorizations=repository,
        commit=AsyncMock(),
    )

    class UnitOfWorkContext:
        async def __aenter__(self):
            return unit_of_work

        async def __aexit__(self, *_args):
            return None

    monkeypatch.setattr(
        task_module, "SqlAlchemyCatalogUnitOfWork", lambda _factory: UnitOfWorkContext()
    )
    monkeypatch.setattr(task_module, "PersistNormalizedSourceItem", lambda _uow: "persistence")

    captured: dict[str, object] = {}

    class Inspector:
        def __init__(self, *, unit_of_work, persist_source_item, fetcher_factory) -> None:
            captured["unit_of_work"] = unit_of_work
            captured["persistence"] = persist_source_item
            captured["fetcher_factory"] = fetcher_factory

        async def execute(self, command):
            captured["command"] = command
            return SimpleNamespace(
                persisted_item=SimpleNamespace(
                    source_item=SimpleNamespace(source_item_id=page_source_item_id, version=4)
                ),
                snapshot=SimpleNamespace(status_code=200, bytes_received=123),
            )

    class Recorder:
        def __init__(self, _unit_of_work) -> None:
            pass

        async def execute(self, command):
            captured["verification_command"] = command
            return object()

    monkeypatch.setattr(
        task_module.inspect_official_opportunity_page,
        "InspectOfficialOpportunityPage",
        Inspector,
    )
    monkeypatch.setattr(task_module, "RecordOpportunityPageVerification", Recorder)

    service = SourceConnectorTaskService(object(), Mock())
    await service.inspect_application_page(
        opportunity_id=opportunity_id,
        opportunity_version=3,
        application_url="https://Funder.Example/apply",
        discovery_source_id=discovery_source_id,
        source_item_id=source_item_id,
    )

    repository.find_current_approved_by_host.assert_awaited_once_with("funder.example")
    inspect_command = captured["command"]
    assert inspect_command.operator_source_id == operator_source_id
    assert inspect_command.operator_source_id != discovery_source_id
    assert inspect_command.page_url == "https://Funder.Example/apply"
    assert inspect_command.purpose == "opportunity_verification"

    verification_command = captured["verification_command"]
    assert verification_command.opportunity_id == opportunity_id
    assert verification_command.opportunity_version == 3
    assert verification_command.status is PageInspectionStatus.UNCONFIRMED
    assert verification_command.status_reason == "FETCH_SUCCEEDED_REQUIRES_HUMAN_REVIEW"
    assert verification_command.operator_source_id == operator_source_id
    assert verification_command.page_source_item_id == page_source_item_id
    assert verification_command.page_source_item_version == 4


@pytest.mark.asyncio
async def test_page_inspection_persists_ambiguous_status_without_selecting_operator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from opportunity_agent.domain.opportunities.entities.page_verification import (
        PageInspectionStatus,
    )

    discovery_source_id = new_entity_id()
    operator_a = new_entity_id()
    operator_b = new_entity_id()
    opportunity_id = new_entity_id()
    revisions = (
        SimpleNamespace(authorization=SimpleNamespace(source_id=discovery_source_id)),
        SimpleNamespace(authorization=SimpleNamespace(source_id=operator_a)),
        SimpleNamespace(authorization=SimpleNamespace(source_id=operator_b)),
    )
    repository = SimpleNamespace(find_current_approved_by_host=AsyncMock(return_value=revisions))
    unit_of_work = SimpleNamespace(
        source_authorizations=repository,
        commit=AsyncMock(),
    )

    class UnitOfWorkContext:
        async def __aenter__(self):
            return unit_of_work

        async def __aexit__(self, *_args):
            return None

    monkeypatch.setattr(
        task_module, "SqlAlchemyCatalogUnitOfWork", lambda _factory: UnitOfWorkContext()
    )
    captured: dict[str, object] = {}

    class Recorder:
        def __init__(self, _unit_of_work) -> None:
            pass

        async def execute(self, command):
            captured["verification_command"] = command
            return object()

    class ForbiddenInspector:
        def __init__(self, **_kwargs) -> None:
            raise AssertionError("Ambiguous host ownership must not trigger a fetch.")

    monkeypatch.setattr(task_module, "RecordOpportunityPageVerification", Recorder)
    monkeypatch.setattr(
        task_module.inspect_official_opportunity_page,
        "InspectOfficialOpportunityPage",
        ForbiddenInspector,
    )

    await SourceConnectorTaskService(object(), Mock()).inspect_application_page(
        opportunity_id=opportunity_id,
        opportunity_version=2,
        application_url="https://funder.example/apply",
        discovery_source_id=discovery_source_id,
        source_item_id=new_entity_id(),
    )

    repository.find_current_approved_by_host.assert_awaited_once_with("funder.example")
    verification_command = captured["verification_command"]
    assert verification_command.status is PageInspectionStatus.AMBIGUOUS
    assert verification_command.status_reason == "MULTIPLE_APPROVED_OPERATOR_SOURCES"
    assert verification_command.operator_source_id is None


@pytest.mark.asyncio
async def test_page_inspection_records_missing_operator_as_ambiguous(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from opportunity_agent.domain.opportunities.entities.page_verification import (
        PageInspectionStatus,
    )

    discovery_source_id = new_entity_id()
    repository = SimpleNamespace(find_current_approved_by_host=AsyncMock(return_value=()))
    unit_of_work = SimpleNamespace(
        source_authorizations=repository,
        commit=AsyncMock(),
    )

    class UnitOfWorkContext:
        async def __aenter__(self):
            return unit_of_work

        async def __aexit__(self, *_args):
            return None

    monkeypatch.setattr(
        task_module, "SqlAlchemyCatalogUnitOfWork", lambda _factory: UnitOfWorkContext()
    )
    captured: dict[str, object] = {}

    class Recorder:
        def __init__(self, _unit_of_work) -> None:
            pass

        async def execute(self, command):
            captured["verification_command"] = command
            return object()

    monkeypatch.setattr(task_module, "RecordOpportunityPageVerification", Recorder)
    await SourceConnectorTaskService(object(), Mock()).inspect_application_page(
        opportunity_id=new_entity_id(),
        opportunity_version=1,
        application_url="https://unregistered.example/apply",
        discovery_source_id=discovery_source_id,
        source_item_id=new_entity_id(),
    )

    verification_command = captured["verification_command"]
    assert verification_command.status is PageInspectionStatus.AMBIGUOUS
    assert verification_command.status_reason == "NO_APPROVED_OPERATOR_SOURCE"
    assert verification_command.operator_source_id is None


@pytest.mark.asyncio
async def test_page_inspection_persists_governance_denial_as_blocked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from opportunity_agent.application.errors import SourceUsageDenied
    from opportunity_agent.domain.opportunities.entities.page_verification import (
        PageInspectionStatus,
    )
    from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
        UsageDenialReason,
    )

    discovery_source_id = new_entity_id()
    operator_source_id = new_entity_id()
    opportunity_id = new_entity_id()
    revision = SimpleNamespace(authorization=SimpleNamespace(source_id=operator_source_id))
    repository = SimpleNamespace(find_current_approved_by_host=AsyncMock(return_value=(revision,)))
    unit_of_work = SimpleNamespace(
        source_authorizations=repository,
        commit=AsyncMock(),
    )

    class UnitOfWorkContext:
        async def __aenter__(self):
            return unit_of_work

        async def __aexit__(self, *_args):
            return None

    monkeypatch.setattr(
        task_module, "SqlAlchemyCatalogUnitOfWork", lambda _factory: UnitOfWorkContext()
    )
    captured: dict[str, object] = {}

    class Inspector:
        def __init__(self, **_kwargs) -> None:
            pass

        async def execute(self, _command):
            raise SourceUsageDenied(
                str(operator_source_id),
                UsageDenialReason.DESTINATION_HOST_NOT_APPROVED,
            )

    class Recorder:
        def __init__(self, _unit_of_work) -> None:
            pass

        async def execute(self, command):
            captured["verification_command"] = command
            return object()

    monkeypatch.setattr(
        task_module.inspect_official_opportunity_page,
        "InspectOfficialOpportunityPage",
        Inspector,
    )
    monkeypatch.setattr(task_module, "RecordOpportunityPageVerification", Recorder)

    await SourceConnectorTaskService(object(), Mock()).inspect_application_page(
        opportunity_id=opportunity_id,
        opportunity_version=2,
        application_url="https://funder.example/apply",
        discovery_source_id=discovery_source_id,
        source_item_id=new_entity_id(),
    )

    verification_command = captured["verification_command"]
    assert verification_command.status is PageInspectionStatus.BLOCKED
    assert verification_command.status_reason == "DESTINATION_HOST_NOT_APPROVED"
    assert verification_command.operator_source_id == operator_source_id
    assert verification_command.page_source_item_id is None


@pytest.mark.asyncio
async def test_page_inspection_persists_fetch_failure_as_inaccessible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from opportunity_agent.domain.opportunities.entities.page_verification import (
        PageInspectionStatus,
    )

    discovery_source_id = new_entity_id()
    operator_source_id = new_entity_id()
    revision = SimpleNamespace(authorization=SimpleNamespace(source_id=operator_source_id))
    repository = SimpleNamespace(find_current_approved_by_host=AsyncMock(return_value=(revision,)))
    unit_of_work = SimpleNamespace(
        source_authorizations=repository,
        commit=AsyncMock(),
    )

    class UnitOfWorkContext:
        async def __aenter__(self):
            return unit_of_work

        async def __aexit__(self, *_args):
            return None

    monkeypatch.setattr(
        task_module, "SqlAlchemyCatalogUnitOfWork", lambda _factory: UnitOfWorkContext()
    )
    captured: dict[str, object] = {}

    class Inspector:
        def __init__(self, **_kwargs) -> None:
            pass

        async def execute(self, _command):
            raise ValueError("Provider page returned HTTP 503.")

    class Recorder:
        def __init__(self, _unit_of_work) -> None:
            pass

        async def execute(self, command):
            captured["verification_command"] = command
            return object()

    monkeypatch.setattr(
        task_module.inspect_official_opportunity_page,
        "InspectOfficialOpportunityPage",
        Inspector,
    )
    monkeypatch.setattr(task_module, "RecordOpportunityPageVerification", Recorder)

    await SourceConnectorTaskService(object(), Mock()).inspect_application_page(
        opportunity_id=new_entity_id(),
        opportunity_version=1,
        application_url="https://funder.example/apply",
        discovery_source_id=discovery_source_id,
        source_item_id=new_entity_id(),
    )

    verification_command = captured["verification_command"]
    assert verification_command.status is PageInspectionStatus.INACCESSIBLE
    assert verification_command.status_reason == "PAGE_FETCH_FAILED"
    assert verification_command.operator_source_id == operator_source_id


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("empty_pages_before_result", "expect_success"),
    [(1, True), (3, False), (1, False)],
)
async def test_identity_evidence_acquisition_bounds_empty_page_scanning_and_skips_linked_sources(
    monkeypatch: pytest.MonkeyPatch,
    empty_pages_before_result: int,
    expect_success: bool,
) -> None:
    from opportunity_agent.domain.matching import (
        CandidateRetrievalMethod,
        MatchBasis,
        MatchCandidate,
        MatchCriterion,
        MatchOutcome,
        OpportunityMatchEvaluation,
        OpportunityMatchEvaluationStatus,
        OpportunityMatchResolutionCase,
    )
    from opportunity_agent.domain.matching.entities.match_resolution_acquisition_attempt import (
        MatchResolutionAcquisitionAttempt,
        MatchResolutionAcquisitionOutcome,
    )
    from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
        CanonicalOpportunity,
    )
    from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
        OpportunityVersion,
    )
    from opportunity_agent.domain.shared.identifiers import new_entity_id
    from opportunity_agent.messaging.source_connector_task_service import (
        IDENTITY_RESOLUTION_EVIDENCE_ACQUISITION_PURPOSE,
        IDENTITY_RESOLUTION_MAX_EMPTY_PAGES_PER_ATTEMPT,
    )

    now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
    original_source_id = new_entity_id()
    already_linked_source_id = new_entity_id()
    rss_source_id = new_entity_id()
    keyword_source_id = new_entity_id()
    source_item = make_source_item(original_source_id, "origin-1")
    linked_source_item = make_source_item(already_linked_source_id, "linked-1")
    opportunity = CanonicalOpportunity.create(
        title="Benin Climate Innovation Grant",
        category="grant",
        source_item_ids=frozenset({source_item.source_item_id, linked_source_item.source_item_id}),
        organizer="Ministry of Innovation",
        at=now,
    )
    candidate = MatchCandidate(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        opportunity_id=opportunity.opportunity_id,
        opportunity_version=OpportunityVersion(opportunity.version.value),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="candidate-v1",
        retrieved_at=now,
    )
    evaluation = OpportunityMatchEvaluation.create(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=(
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=(new_entity_id(),),
                explanation="Conflicting identity evidence requires an independent source.",
            ),
        ),
        rationale="The canonical identity remains uncertain.",
        compared_source_item_count=2,
        evaluated_at=now,
    )
    case = OpportunityMatchResolutionCase.open(evaluation, at=now)

    linked_items = {
        source_item.source_item_id: source_item,
        linked_source_item.source_item_id: linked_source_item,
    }

    class CatalogUnitOfWork:
        def __init__(self, session_factory) -> None:
            self.source_items = SimpleNamespace(
                get_current=AsyncMock(side_effect=lambda item_id: linked_items.get(item_id))
            )
            self.opportunities = SimpleNamespace(get_current=AsyncMock(return_value=opportunity))

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    events = []
    attempts = []

    class FakeMatchingUnitOfWork:
        def __init__(self, session_factory) -> None:
            self.match_resolution_cases = SimpleNamespace(
                list_waiting_for_evidence=AsyncMock(return_value=(case,)),
                mark_acquisition_checked=AsyncMock(),
            )

            async def reserve_attempt(**kwargs):
                attempts.append(kwargs)
                return MatchResolutionAcquisitionAttempt.start(
                    case_id=kwargs["case_id"],
                    case_revision=kwargs["case_revision"],
                    source_id=kwargs["source_id"],
                    connector_id=kwargs["connector_id"],
                    attempt_number=1,
                    keyword_fingerprint=kwargs["keyword_fingerprint"],
                    at=kwargs["at"],
                )

            async def finish_attempt(attempt):
                events.append(
                    (
                        "finished",
                        attempt.outcome,
                        attempt.result_count,
                        attempt.error_code,
                        attempt.retry_at,
                    )
                )
                expected_outcome = (
                    MatchResolutionAcquisitionOutcome.COMPLETED
                    if expect_success
                    else (
                        MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE
                        if empty_pages_before_result == 3
                        else MatchResolutionAcquisitionOutcome.NO_RESULTS
                    )
                )
                assert attempt.outcome is expected_outcome
                assert attempt.result_count == (2 if expect_success else 0)

            self.match_resolution_acquisition_attempts = SimpleNamespace(
                reserve_attempt=reserve_attempt,
                finish_attempt=finish_attempt,
            )

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def commit(self):
            events.append("commit")

    class Connector:
        def __init__(self, connector_id: str, supports_keyword_discovery: bool) -> None:
            self.connector_id = connector_id
            self.supports_keyword_discovery = supports_keyword_discovery

    connectors = {
        original_source_id: Connector("original-v1", True),
        already_linked_source_id: Connector("linked-v1", True),
        rss_source_id: Connector("rss-atom-feed-v1", False),
        keyword_source_id: Connector("grants-gov-api-v1", True),
    }

    class Registry:
        source_ids = tuple(connectors)

        def get(self, source_id):
            return connectors[source_id]

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", CatalogUnitOfWork)
    monkeypatch.setattr(task_module, "SqlAlchemyMatchingUnitOfWork", FakeMatchingUnitOfWork)

    service = SourceConnectorTaskService(Registry(), object())
    discovery_calls = []

    async def fake_discover(**kwargs):
        assert "commit" in events, "The attempt reservation must commit before external I/O."
        page_number = len(discovery_calls)
        discovery_calls.append(kwargs)
        if page_number < empty_pages_before_result:
            next_start_record_num = (
                page_number + 10 if expect_success or empty_pages_before_result == 3 else 0
            )
            return SimpleNamespace(
                discovery=SimpleNamespace(
                    items=(),
                    pagination=SimpleNamespace(next_start_record_num=next_start_record_num),
                )
            )
        if not expect_success:
            return SimpleNamespace(
                discovery=SimpleNamespace(
                    items=(),
                    pagination=SimpleNamespace(next_start_record_num=0),
                )
            )
        return SimpleNamespace(
            discovery=SimpleNamespace(
                items=(object(), object()),
                pagination=SimpleNamespace(next_start_record_num=page_number + 10),
            )
        )

    monkeypatch.setattr(service, "discover", fake_discover)

    result = await service.acquire_waiting_match_resolution_evidence(limit=7)

    assert result["waiting_cases"] == 1
    assert result["attempts_reserved"] == 1
    expected_outcome = (
        MatchResolutionAcquisitionOutcome.COMPLETED
        if expect_success
        else (
            MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE
            if empty_pages_before_result == IDENTITY_RESOLUTION_MAX_EMPTY_PAGES_PER_ATTEMPT
            else MatchResolutionAcquisitionOutcome.NO_RESULTS
        )
    )
    assert result["completed"] == int(
        expected_outcome is MatchResolutionAcquisitionOutcome.COMPLETED
    )
    assert result["transient_failures"] == int(
        expected_outcome is MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE
    )
    assert result["no_results"] == int(
        expected_outcome is MatchResolutionAcquisitionOutcome.NO_RESULTS
    )
    assert result["cases_with_new_results"] == int(
        expected_outcome is MatchResolutionAcquisitionOutcome.COMPLETED
    )
    assert result["unsupported_connectors_skipped"] == 1
    assert len(attempts) == 1
    assert attempts[0]["case_id"] == case.case_id
    assert attempts[0]["source_id"] == keyword_source_id
    expected_discovery_count = empty_pages_before_result + int(expect_success)
    assert len(discovery_calls) == expected_discovery_count
    assert all(call["source_id"] == keyword_source_id for call in discovery_calls)
    assert all(
        call["purpose"] == IDENTITY_RESOLUTION_EVIDENCE_ACQUISITION_PURPOSE
        for call in discovery_calls
    )
    assert all(call["limit"] == 10 for call in discovery_calls)
    assert all(call["keyword"] == "Benin Climate Innovation Grant" for call in discovery_calls)
    assert all(call["cursor_scope_id"] == case.case_id for call in discovery_calls)
    assert len({call["job_id"] for call in discovery_calls}) == expected_discovery_count
    assert events[0] == "commit"
    assert events[1] == "commit"
    assert events[-1] == "commit"
    finished_event = events[-2]
    assert finished_event[:3] == (
        "finished",
        expected_outcome,
        (2 if expect_success else 0),
    )
    if expected_outcome is MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE:
        assert finished_event[3] == "ACQUISITION_EMPTY_PAGE_LIMIT_REACHED"
        assert finished_event[4] is not None
    else:
        assert finished_event[3] is None
        assert finished_event[4] is None


@pytest.mark.asyncio
async def test_acquisition_commits_expired_lease_recovery_when_no_new_attempt_is_reserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
        OpportunityVersion,
    )

    source_id = new_entity_id()
    item = make_source_item(new_entity_id(), "lease-recovery")
    opportunity_version = OpportunityVersion(1)
    opportunity = SimpleNamespace(
        title="Climate Innovation Grant",
        version=opportunity_version,
        source_item_ids=frozenset({item.source_item_id}),
    )
    candidate = SimpleNamespace(
        source_item_id=item.source_item_id,
        source_item_version=item.version,
        opportunity_id=new_entity_id(),
        opportunity_version=opportunity_version,
    )
    case = SimpleNamespace(
        current_evaluation=SimpleNamespace(candidate=candidate),
        case_id=new_entity_id(),
        revision=1,
    )
    events = []

    class CatalogUnitOfWork:
        def __init__(self, session_factory) -> None:
            self.source_items = SimpleNamespace(get_current=AsyncMock(return_value=item))
            self.opportunities = SimpleNamespace(get_current=AsyncMock(return_value=opportunity))

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    class MatchingUnitOfWork:
        def __init__(self, session_factory) -> None:
            self.match_resolution_cases = SimpleNamespace(
                list_waiting_for_evidence=AsyncMock(return_value=(case,)),
                mark_acquisition_checked=AsyncMock(),
            )

            async def reserve_attempt(**kwargs):
                events.append("expired-lease-closed")
                return None

            self.match_resolution_acquisition_attempts = SimpleNamespace(
                reserve_attempt=reserve_attempt
            )

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def commit(self):
            events.append("commit")

    class Connector:
        connector_id = "grants-gov-api-v1"
        supports_keyword_discovery = True

    class Registry:
        source_ids = (source_id,)

        def get(self, requested_source_id):
            assert requested_source_id == source_id
            return Connector()

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", CatalogUnitOfWork)
    monkeypatch.setattr(task_module, "SqlAlchemyMatchingUnitOfWork", MatchingUnitOfWork)

    service = SourceConnectorTaskService(Registry(), object())
    result = await service.acquire_waiting_match_resolution_evidence()

    assert result["waiting_cases"] == 1
    assert result["attempts_reserved"] == 0
    assert events == ["commit", "expired-lease-closed", "commit"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "expected_outcome", "expected_error_code", "retryable"),
    [
        pytest.param(
            OperationalError("query", {}, RuntimeError("connection lost")),
            "transient_failure",
            "PERSISTENCE_TEMPORARILY_UNAVAILABLE",
            True,
            id="database-operational-error",
        ),
        pytest.param(
            InterfaceError("query", {}, RuntimeError("connection closed")),
            "transient_failure",
            "PERSISTENCE_TEMPORARILY_UNAVAILABLE",
            True,
            id="database-interface-error",
        ),
        pytest.param(
            SqlAlchemyTimeoutError("connection pool timed out"),
            "transient_failure",
            "PERSISTENCE_TEMPORARILY_UNAVAILABLE",
            True,
            id="database-pool-timeout",
        ),
        pytest.param(
            IntegrityError("query", {}, RuntimeError("constraint violation")),
            "permanent_failure",
            "ACQUISITION_WORKFLOW_FAILED",
            False,
            id="integrity-error-is-not-retried",
        ),
        pytest.param(
            RuntimeError("unexpected application bug"),
            "permanent_failure",
            "ACQUISITION_WORKFLOW_FAILED",
            False,
            id="application-error-is-not-retried",
        ),
    ],
)
async def test_identity_evidence_acquisition_records_failure_and_retry_policy(
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    expected_outcome: str,
    expected_error_code: str,
    retryable: bool,
) -> None:
    """Exercise failure classification through reservation, worker and audit persistence."""
    from datetime import timedelta

    from opportunity_agent.domain.matching.entities.match_resolution_acquisition_attempt import (
        MatchResolutionAcquisitionAttempt,
    )

    source_id = new_entity_id()
    acquisition_source_id = new_entity_id()
    source_item = make_source_item(source_id, "acquisition-failure")
    opportunity = SimpleNamespace(
        title="Benin Climate Innovation Grant",
        version=1,
        source_item_ids=frozenset({source_item.source_item_id}),
    )
    candidate = SimpleNamespace(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        opportunity_id=new_entity_id(),
        opportunity_version=opportunity.version,
    )
    case = SimpleNamespace(
        current_evaluation=SimpleNamespace(candidate=candidate),
        case_id=new_entity_id(),
        revision=3,
    )
    reserved_attempts = []
    finished_attempts = []
    commits = []

    class CatalogUnitOfWork:
        def __init__(self, session_factory) -> None:
            self.source_items = SimpleNamespace(get_current=AsyncMock(return_value=source_item))
            self.opportunities = SimpleNamespace(get_current=AsyncMock(return_value=opportunity))

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    class MatchingUnitOfWork:
        def __init__(self, session_factory) -> None:
            self.match_resolution_cases = SimpleNamespace(
                list_waiting_for_evidence=AsyncMock(return_value=(case,)),
                mark_acquisition_checked=AsyncMock(),
            )
            self.match_resolution_acquisition_attempts = SimpleNamespace(
                reserve_attempt=self.reserve_attempt,
                finish_attempt=self.finish_attempt,
            )

        async def reserve_attempt(self, **kwargs):
            reserved_attempts.append(kwargs)
            return MatchResolutionAcquisitionAttempt.start(
                case_id=kwargs["case_id"],
                case_revision=kwargs["case_revision"],
                source_id=kwargs["source_id"],
                connector_id=kwargs["connector_id"],
                attempt_number=1,
                keyword_fingerprint=kwargs["keyword_fingerprint"],
                at=kwargs["at"],
            )

        async def finish_attempt(self, attempt):
            finished_attempts.append(attempt)

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

        async def commit(self):
            commits.append("commit")

    class Connector:
        connector_id = "grants-gov-api-v1"
        supports_keyword_discovery = True

    class Registry:
        source_ids = (acquisition_source_id,)

        def get(self, requested_source_id):
            assert requested_source_id == acquisition_source_id
            return Connector()

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", CatalogUnitOfWork)
    monkeypatch.setattr(task_module, "SqlAlchemyMatchingUnitOfWork", MatchingUnitOfWork)

    service = SourceConnectorTaskService(Registry(), Mock())

    async def fail_discovery(**kwargs):
        raise error

    monkeypatch.setattr(service, "discover", fail_discovery)
    result = await service.acquire_waiting_match_resolution_evidence()

    assert result["attempts_reserved"] == 1
    assert result["transient_failures"] == int(retryable)
    assert result["permanent_failures"] == int(not retryable)
    assert len(reserved_attempts) == 1
    assert len(finished_attempts) == 1
    finished = finished_attempts[0]
    assert finished.outcome.value == expected_outcome
    assert finished.error_code == expected_error_code
    assert len(commits) == 3  # Queue rotation, reservation, and outcome audit.

    if retryable:
        assert finished.retry_at is not None
        retry_delay = finished.retry_at - reserved_attempts[0]["at"]
        assert timedelta(seconds=60) <= retry_delay < timedelta(seconds=61)
    else:
        assert finished.retry_at is None


@pytest.mark.asyncio
async def test_grants_gov_cursor_is_not_advanced_when_match_candidate_generation_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep the page retryable when downstream identity matching fails after projection."""
    source_id = new_entity_id()
    job_id = new_entity_id()
    query_fingerprint = "9" * 64
    item = make_source_item(source_id, "candidate-generation-retry-required")
    pagination = SimpleNamespace(
        query_fingerprint=query_fingerprint,
        expected_start_record_num=0,
        page_start_record_num=0,
        next_start_record_num=10,
        total_results=10,
        page_size=10,
        page_fingerprint="8" * 64,
    )
    expected = SimpleNamespace(
        discovery=SimpleNamespace(pagination=pagination),
        persisted_items=(SimpleNamespace(source_item=item),),
    )
    created_uows = []
    opportunity = SimpleNamespace(
        opportunity_id=new_entity_id(),
        version=SimpleNamespace(value=1),
        application_url=None,
    )

    class Connector:
        connector_id = "grants-gov-api-v1"
        access_method = SourceAccessMethod.OFFICIAL_API
        content_type = "application/json"

        def discovery_cursor_key(self, request):
            return query_fingerprint

    class Registry:
        def get(self, requested_source_id):
            assert requested_source_id == source_id
            return Connector()

    class CursorRepository:
        def __init__(self) -> None:
            self.advance = AsyncMock()

        async def get_current(self, requested_source_id, requested_key):
            assert requested_source_id == source_id
            assert requested_key == query_fingerprint
            return None

    class UnitOfWork:
        def __init__(self) -> None:
            self.source_discovery_cursors = CursorRepository()
            self.commit = AsyncMock()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    def make_uow(session_factory):
        uow = UnitOfWork()
        created_uows.append(uow)
        return uow

    class DiscoveryWorkflow:
        def __init__(self, *args) -> None:
            pass

        async def execute(self, command):
            assert command.start_record_num == 0
            return expected

    class Extractor:
        analyzer_version = "grants-gov-structured-metadata-v1"
        prompt_version = "not_applicable_deterministic_extractor"
        schema_version = "grants-gov-assertions-v1"

    class ExtractionWorkflow:
        def __init__(self, **kwargs) -> None:
            pass

        async def execute(self, command):
            assert command.source_item is item
            return SimpleNamespace(
                assessments=(),
                persisted=True,
                analyzer_version=Extractor.analyzer_version,
            )

    class ProjectionWorkflow:
        def __init__(self, **kwargs) -> None:
            pass

        async def execute(self, command):
            assert command.source_item is item
            return SimpleNamespace(
                outcome=OpportunityProjectionOutcome.CREATED,
                opportunity=opportunity,
                candidates=(),
                reason=None,
            )

    class ReadyCaseReevaluationWorkflow:
        def __init__(self, **kwargs) -> None:
            pass

        async def execute(self, command):
            return SimpleNamespace(
                ready_case_count=0,
                processed_case_count=0,
                resolved_case_count=0,
                superseded_case_count=0,
                waiting_case_count=0,
                blocked_decision_count=0,
                ambiguous_source_case_count=0,
            )

    class CandidateWorkflow:
        def __init__(self, unit_of_work) -> None:
            pass

        async def execute(self, command):
            assert command.source_opportunity is opportunity
            raise RuntimeError("simulated candidate generation failure")

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", make_uow)
    monkeypatch.setattr(task_module, "SqlAlchemyMatchingUnitOfWork", lambda factory: object())
    monkeypatch.setattr(task_module, "DiscoverSourceItems", DiscoveryWorkflow)
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda uow: "evaluator")
    monkeypatch.setattr(task_module, "RecordSourceOperationalStatus", lambda uow: "recorder")
    monkeypatch.setattr(task_module, "PersistNormalizedSourceItem", lambda uow: "persistence")
    monkeypatch.setattr(task_module, "GrantsGovMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "EUFundingTendersMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "ExtractSourceItemAssertions", ExtractionWorkflow)
    monkeypatch.setattr(task_module, "ProjectSourceItemOpportunity", ProjectionWorkflow)
    monkeypatch.setattr(
        task_module, "ReevaluateReadyMatchResolutionCases", ReadyCaseReevaluationWorkflow
    )
    monkeypatch.setattr(task_module, "GenerateOpportunityMatchCandidates", CandidateWorkflow)
    monkeypatch.setattr(
        task_module,
        "SqlAlchemySourceAssertionUnitOfWork",
        lambda session_factory: "assertion-uow",
    )

    with pytest.raises(RuntimeError, match="simulated candidate generation failure"):
        await SourceConnectorTaskService(Registry(), Mock()).discover(
            source_id=source_id,
            purpose="opportunity_discovery",
            job_id=job_id,
            limit=10,
        )

    assert created_uows
    for uow in created_uows:
        uow.source_discovery_cursors.advance.assert_not_awaited()
        uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_validation_gate_persists_review_decisions_and_skips_canonical_projection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A category-scoped rollout holds a no-profile Source Item before projection."""
    from opportunity_agent.configuration import ValidationEngineRolloutSettings
    from opportunity_agent.domain.matching.value_objects.source_item_deduplication_outcome import (
        SourceItemDeduplicationOutcome,
    )
    from opportunity_agent.domain.validation.value_objects.source_item_validation_status import (
        SourceItemValidationStatus,
    )

    source_id = new_entity_id()
    item = make_source_item(source_id, "scholarship-review")
    captured: dict[str, object] = {}
    assessment = SimpleNamespace(
        assessment_id=new_entity_id(),
        evaluation_key="e" * 64,
        candidate_category="scholarship",
        context_key="general",
        status=SourceItemValidationStatus.NO_APPROVED_PROFILE,
        reasons=("no_approved_validation_profile",),
    )
    decision = SimpleNamespace(
        decision_id=new_entity_id(),
        outcome=SourceItemDeduplicationOutcome.REVIEW_REQUIRED,
        reasons=("no_approved_validation_profile",),
        selected_opportunity_id=None,
    )

    class Extractor:
        analyzer_version = "grants-gov-structured-metadata-v1"
        prompt_version = "not_applicable_deterministic_extractor"
        schema_version = "grants-gov-assertions-v1"

    class ExtractionWorkflow:
        def __init__(self, **kwargs) -> None:
            captured["extractor"] = kwargs["extractor"]

        async def execute(self, command):
            captured["extraction_command"] = command
            return SimpleNamespace(
                assessments=(),
                persisted=True,
                analyzer_version=Extractor.analyzer_version,
            )

    class ProjectionWorkflow:
        def __init__(self, **kwargs) -> None:
            pass

        async def classify_candidate_category(self, source_item):
            assert source_item is item
            return "SCHOLARSHIP"

        async def execute(self, command):
            raise AssertionError("A review decision must not reach canonical projection.")

    class ValidationWorkflow:
        def __init__(self, unit_of_work) -> None:
            captured["validation_uow"] = unit_of_work

        async def execute(self, command):
            captured["validation_command"] = command
            return SimpleNamespace(assessment=assessment, created=True)

    class DeduplicationWorkflow:
        def __init__(self, unit_of_work, *, assertion_extractors) -> None:
            captured["deduplication_uow"] = unit_of_work
            captured["assertion_extractors"] = assertion_extractors

        async def execute(self, command):
            captured["deduplication_command"] = command
            return SimpleNamespace(decision=decision, created=True)

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", lambda factory: "catalog-uow")
    monkeypatch.setattr(
        task_module,
        "SqlAlchemySourceAssertionUnitOfWork",
        lambda factory: "assertion-uow",
    )
    monkeypatch.setattr(task_module, "GrantsGovMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "EUFundingTendersMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "RssOpportunityMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "ExtractSourceItemAssertions", ExtractionWorkflow)
    monkeypatch.setattr(task_module, "ProjectSourceItemOpportunity", ProjectionWorkflow)
    monkeypatch.setattr(task_module, "EvaluateSourceItemValidation", ValidationWorkflow)
    monkeypatch.setattr(task_module, "EvaluateSourceItemDeduplication", DeduplicationWorkflow)

    service = SourceConnectorTaskService(
        Mock(),
        Mock(),
        validation_engine_settings=ValidationEngineRolloutSettings(
            enforced_categories="scholarship"
        ),
    )
    await service._extract_source_item_assertions(
        connector=SimpleNamespace(
            connector_id="grants-gov-api-v1",
            access_method=SourceAccessMethod.OFFICIAL_API,
            content_type="application/json",
        ),
        result=SimpleNamespace(persisted_items=(SimpleNamespace(source_item=item),)),
        purpose="opportunity_discovery",
    )

    validation_command = captured["validation_command"]
    assert validation_command.source_item_id == item.source_item_id
    assert validation_command.source_item_version == item.version
    assert validation_command.candidate_category == "scholarship"
    assert validation_command.context_key == "general"
    assert validation_command.analyzer_version == Extractor.analyzer_version
    assert captured["deduplication_command"].validation_evaluation_key == assessment.evaluation_key
    assert set(captured["assertion_extractors"]) == {
        "edx-course-catalog-api-v1",
        "grants-gov-api-v1",
        "grants-watch-funding-api-v2",
        "the-stack-public-jobs-api-v1",
        "world-bank-procurement-notice-api-v1",
        "ted-public-notices-search-api-v3",
        "eu-funding-tenders-api-v1",
        "rss-atom-feed-v1",
        "jubajobs-jobs-rss-v1",
        "jubajobs-tenders-rss-v1",
        "jubajobs-opportunities-rss-v1",
        "jobicy-public-jobs-api-v1",
        "himalayas-remote-jobs-public-api-v1",
        "leboursier-catalogue-web-v1",
        "opportunities-for-africans-rss-v1",
    }


@pytest.mark.asyncio
async def test_stage_c_link_to_existing_appends_canonical_source_link_idempotently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A decisive Stage B link attaches provenance without replacing canonical facts."""
    from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
        CanonicalOpportunity,
    )

    source_id = new_entity_id()
    existing_source_item = make_source_item(source_id, "already-canonical")
    new_source_item = make_source_item(source_id, "new-source-record")
    now = datetime.now(UTC)
    canonical = CanonicalOpportunity.create(
        title="Existing scholarship call",
        category="SCHOLARSHIP",
        source_item_ids=frozenset({existing_source_item.source_item_id}),
        at=now,
        organizer="Original organizer",
        description="Original verified description",
    )

    class UnitOfWork:
        def __init__(self) -> None:
            self.source_items = SimpleNamespace(get_current=AsyncMock(return_value=new_source_item))
            self.opportunities = SimpleNamespace(
                list_current_for_source_item=AsyncMock(return_value=()),
                get_current=AsyncMock(return_value=canonical),
                get_linked_source_item_version=AsyncMock(return_value=None),
                add_revision=AsyncMock(),
            )
            self.commit = AsyncMock()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    unit_of_work = UnitOfWork()
    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", lambda factory: unit_of_work)
    service = SourceConnectorTaskService(Mock(), Mock())
    decision = SimpleNamespace(
        selected_opportunity_id=canonical.opportunity_id,
        selected_opportunity_version=canonical.version,
    )

    linked = await service._link_source_item_to_canonical(
        source_item=new_source_item,
        decision=decision,
    )

    assert linked.opportunity_id == canonical.opportunity_id
    assert linked.version.value == canonical.version.value + 1
    assert linked.source_item_ids == frozenset(
        {existing_source_item.source_item_id, new_source_item.source_item_id}
    )
    assert linked.title == canonical.title
    assert linked.description == canonical.description
    unit_of_work.opportunities.add_revision.assert_awaited_once()
    revised = unit_of_work.opportunities.add_revision.await_args.args[0]
    assert revised == linked
    unit_of_work.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_stage_c_link_to_existing_retry_does_not_append_duplicate_revision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Replaying a committed link returns the current canonical snapshot unchanged."""
    from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
        CanonicalOpportunity,
    )

    source_id = new_entity_id()
    existing_source_item = make_source_item(source_id, "already-canonical-retry")
    new_source_item = make_source_item(source_id, "new-source-retry")
    now = datetime.now(UTC)
    canonical = CanonicalOpportunity.create(
        title="Existing opportunity",
        category="SCHOLARSHIP",
        source_item_ids=frozenset(
            {existing_source_item.source_item_id, new_source_item.source_item_id}
        ),
        at=now,
    )

    class UnitOfWork:
        def __init__(self) -> None:
            self.source_items = SimpleNamespace(get_current=AsyncMock(return_value=new_source_item))
            self.opportunities = SimpleNamespace(
                list_current_for_source_item=AsyncMock(return_value=()),
                get_current=AsyncMock(return_value=canonical),
                get_linked_source_item_version=AsyncMock(return_value=new_source_item.version),
                add_revision=AsyncMock(),
            )
            self.commit = AsyncMock()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    unit_of_work = UnitOfWork()
    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", lambda factory: unit_of_work)
    service = SourceConnectorTaskService(Mock(), Mock())

    linked = await service._link_source_item_to_canonical(
        source_item=new_source_item,
        decision=SimpleNamespace(
            selected_opportunity_id=canonical.opportunity_id,
            selected_opportunity_version=canonical.version,
        ),
    )

    assert linked is canonical
    unit_of_work.opportunities.add_revision.assert_not_awaited()
    unit_of_work.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_stage_c_projects_new_canonical_only_after_accepted_validation_and_create_decision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CREATE_NEW is the only Stage B outcome that invokes a fresh projection."""
    from opportunity_agent.configuration import ValidationEngineRolloutSettings
    from opportunity_agent.domain.matching.value_objects.source_item_deduplication_outcome import (
        SourceItemDeduplicationOutcome,
    )
    from opportunity_agent.domain.validation.value_objects.source_item_validation_status import (
        SourceItemValidationStatus,
    )

    item = make_source_item(new_entity_id(), "approved-scholarship-new")
    assessment = SimpleNamespace(
        assessment_id=new_entity_id(),
        evaluation_key="f" * 64,
        candidate_category="scholarship",
        context_key="general",
        status=SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION,
        reasons=(),
    )
    decision = SimpleNamespace(
        decision_id=new_entity_id(),
        outcome=SourceItemDeduplicationOutcome.CREATE_NEW,
        reasons=("no_existing_canonical_candidate_found",),
        selected_opportunity_id=None,
    )
    captured: dict[str, object] = {}

    class Extractor:
        analyzer_version = "grants-gov-structured-metadata-v1"
        prompt_version = "not_applicable_deterministic_extractor"
        schema_version = "grants-gov-assertions-v1"

    class ExtractionWorkflow:
        def __init__(self, **kwargs) -> None:
            pass

        async def execute(self, command):
            return SimpleNamespace(
                assessments=(),
                persisted=True,
                analyzer_version=Extractor.analyzer_version,
            )

    class ProjectionWorkflow:
        def __init__(self, **kwargs) -> None:
            pass

        async def classify_candidate_category(self, source_item):
            return "SCHOLARSHIP"

        async def execute(self, command):
            captured["projection_command"] = command
            return SimpleNamespace(
                outcome=OpportunityProjectionOutcome.INSUFFICIENT_EXPLICIT_DATA,
                opportunity=None,
                candidates=(),
                reason="fixture_has_no_explicit_assertions",
            )

    class ValidationWorkflow:
        def __init__(self, unit_of_work) -> None:
            pass

        async def execute(self, command):
            captured["validation_command"] = command
            return SimpleNamespace(assessment=assessment, created=True)

    class DeduplicationWorkflow:
        def __init__(self, unit_of_work, *, assertion_extractors) -> None:
            pass

        async def execute(self, command):
            captured["deduplication_command"] = command
            return SimpleNamespace(decision=decision, created=True)

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", lambda factory: "catalog-uow")
    monkeypatch.setattr(
        task_module,
        "SqlAlchemySourceAssertionUnitOfWork",
        lambda factory: "assertion-uow",
    )
    monkeypatch.setattr(task_module, "GrantsGovMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "EUFundingTendersMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "RssOpportunityMetadataExtractor", Extractor)
    monkeypatch.setattr(task_module, "ExtractSourceItemAssertions", ExtractionWorkflow)
    monkeypatch.setattr(task_module, "ProjectSourceItemOpportunity", ProjectionWorkflow)
    monkeypatch.setattr(task_module, "EvaluateSourceItemValidation", ValidationWorkflow)
    monkeypatch.setattr(task_module, "EvaluateSourceItemDeduplication", DeduplicationWorkflow)

    service = SourceConnectorTaskService(
        Mock(),
        Mock(),
        validation_engine_settings=ValidationEngineRolloutSettings(
            enforced_categories="scholarship"
        ),
    )
    await service._extract_source_item_assertions(
        connector=SimpleNamespace(
            connector_id="grants-gov-api-v1",
            access_method=SourceAccessMethod.OFFICIAL_API,
            content_type="application/json",
        ),
        result=SimpleNamespace(persisted_items=(SimpleNamespace(source_item=item),)),
        purpose="opportunity_discovery",
    )

    assert captured["validation_command"].candidate_category == "scholarship"
    assert captured["deduplication_command"].validation_evaluation_key == assessment.evaluation_key
    assert captured["projection_command"].source_item is item


@pytest.mark.asyncio
async def test_discovery_resumes_and_advances_opaque_provider_cursor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Opaque provider tokens are forwarded unchanged and CAS-advanced after processing."""
    from opportunity_agent.application.contracts.connectors.source_connector import (
        ConnectorPagination,
    )
    from opportunity_agent.application.contracts.source_discovery_cursor import (
        SourceDiscoveryCursor,
    )

    source_id = new_entity_id()
    job_id = new_entity_id()
    query_fingerprint = "f" * 64
    previous_fingerprint = "e" * 64
    current_token = "opaque-token-from-provider"
    next_token = "next-opaque-token-from-provider"
    now = datetime.now(UTC)
    existing = SourceDiscoveryCursor(
        source_id=source_id,
        query_fingerprint=query_fingerprint,
        next_start_record_num=0,
        total_results=0,
        last_page_start_record_num=0,
        last_page_size=10,
        last_page_fingerprint=previous_fingerprint,
        updated_at=now,
        next_cursor_token=current_token,
    )
    pagination = ConnectorPagination(
        query_fingerprint=query_fingerprint,
        expected_start_record_num=0,
        page_start_record_num=0,
        next_start_record_num=0,
        total_results=0,
        page_size=7,
        page_fingerprint="d" * 64,
        uses_opaque_cursor=True,
        expected_cursor_token=current_token,
        next_cursor_token=next_token,
    )
    expected = SimpleNamespace(discovery=SimpleNamespace(pagination=pagination))
    captured: dict[str, object] = {}

    class Connector:
        connector_id = "jobicy-public-jobs-api-v1"

        def discovery_cursor_key(self, request):
            return query_fingerprint

    class Registry:
        def get(self, received_source_id):
            assert received_source_id == source_id
            return Connector()

    class CursorRepository:
        async def get_current(self, received_source_id, received_key):
            assert received_source_id == source_id
            assert received_key == query_fingerprint
            return existing

        async def advance(
            self,
            cursor,
            *,
            expected_start_record_num,
            expected_cursor_token=None,
        ):
            captured["advanced_cursor"] = cursor
            captured["expected_offset"] = expected_start_record_num
            captured["expected_cursor_token"] = expected_cursor_token

    class UnitOfWork:
        def __init__(self):
            self.source_discovery_cursors = CursorRepository()
            self.commit = AsyncMock()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    def make_uow(_session_factory):
        return UnitOfWork()

    class Workflow:
        def __init__(self, *args):
            pass

        async def execute(self, command):
            captured["command"] = command
            return expected

    async def no_extract(self, **kwargs):
        return None

    monkeypatch.setattr(task_module, "SqlAlchemyCatalogUnitOfWork", make_uow)
    monkeypatch.setattr(task_module, "DiscoverSourceItems", Workflow)
    monkeypatch.setattr(task_module, "EvaluateSourceUsage", lambda uow: "evaluator")
    monkeypatch.setattr(task_module, "RecordSourceOperationalStatus", lambda uow: "recorder")
    monkeypatch.setattr(task_module, "PersistNormalizedSourceItem", lambda uow: "persistence")
    monkeypatch.setattr(SourceConnectorTaskService, "_extract_source_item_assertions", no_extract)

    result = await SourceConnectorTaskService(Registry(), Mock()).discover(
        source_id=source_id,
        purpose="opportunity_discovery",
        job_id=job_id,
        limit=10,
    )

    assert result is expected
    command = captured["command"]
    assert command.cursor_token == current_token
    assert command.previous_page_fingerprint == previous_fingerprint
    assert command.start_record_num == 0
    assert captured["expected_offset"] == 0
    assert captured["expected_cursor_token"] == current_token
    saved = captured["advanced_cursor"]
    assert saved.next_cursor_token == next_token
    assert saved.next_start_record_num == 0
    assert saved.last_page_fingerprint == "d" * 64


@pytest.mark.asyncio
async def test_himalayas_status_sync_records_active_and_closed_provider_observations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import httpx

    from opportunity_agent.domain.shared.identifiers import EntityId
    from opportunity_agent.integrations.himalayas_remote_jobs_api_connector import (
        HimalayasListingStatus,
        HimalayasRemoteJobsApiConnector,
    )

    source_id = new_entity_id()
    active_id = "aflatoun-international/open-role"
    closed_id = "aflatoun-international/closed-role"
    recorded: dict[str, object] = {}

    active_job = {
        "guid": "https://himalayas.app/companies/aflatoun-international/jobs/open-role",
        "expiryDate": "2027-01-30T00:00:00Z",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/open-role"):
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json={"job": active_job},
            )
        if request.url.path.endswith("/closed-role"):
            return httpx.Response(410, headers={"content-type": "application/json"})
        raise AssertionError("Unexpected Himalayas endpoint")

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        trust_env=False,
    )
    connector = HimalayasRemoteJobsApiConnector(
        source_id=EntityId(source_id),
        http_client=client,
    )

    class AllowedUsage:
        def __init__(self, _unit_of_work) -> None:
            pass

        async def execute(self, _command):
            return SimpleNamespace(
                decision=SimpleNamespace(
                    allowed=True,
                    denial_reason=None,
                    operational_status=OperationalStatus.ENABLED,
                )
            )

    class FakeRepository:
        def __init__(self, _session) -> None:
            pass

        async def list_external_job_ids(self, _source_id, *, stale_before, limit):
            assert limit == 20
            assert stale_before.tzinfo is not None
            return (active_id, closed_id)

        async def record_statuses(self, _source_id, statuses, *, checked_at):
            recorded["statuses"] = statuses
            recorded["checked_at"] = checked_at

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        def begin(self):
            return self

    monkeypatch.setattr(task_module, "EvaluateSourceUsage", AllowedUsage)
    monkeypatch.setattr(
        task_module,
        "SqlAlchemyHimalayasListingStatusRepository",
        FakeRepository,
    )
    service = SourceConnectorTaskService(
        SimpleNamespace(get=Mock(return_value=connector)),
        Mock(return_value=FakeSession()),
    )
    try:
        summary = await service.sync_himalayas_listing_statuses(EntityId(source_id))
    finally:
        await client.aclose()

    assert summary == {
        "status": "completed",
        "source_id": str(source_id),
        "checked": 2,
        "active": 1,
        "closed": 1,
    }
    assert recorded["statuses"] == {
        active_id: HimalayasListingStatus.ACTIVE,
        closed_id: HimalayasListingStatus.CLOSED,
    }
    assert recorded["checked_at"].tzinfo is not None
