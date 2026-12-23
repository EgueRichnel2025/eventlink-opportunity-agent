"""Tests for background-task composition of already-governed application workflows."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.messaging import source_connector_task_service as task_module
from opportunity_agent.messaging.source_connector_task_service import SourceConnectorTaskService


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
