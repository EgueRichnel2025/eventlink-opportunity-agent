"""Tests for background-task composition of already-governed application workflows."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from opportunity_agent.application.contracts.results import OpportunityProjectionOutcome
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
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


def make_source_item(
    source_id,
    external_item_id: str,
    *,
    connector_id: str = "grants-gov-api-v1",
) -> SourceItem:
    url = (
        f"https://feed.example/opportunities/{external_item_id}"
        if connector_id == "rss-atom-feed-v1"
        else f"https://www.grants.gov/search-results-detail/{external_item_id}"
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

        async def advance(self, cursor, *, expected_start_record_num):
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
        "grants-gov-api-v1",
        "rss-atom-feed-v1",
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
