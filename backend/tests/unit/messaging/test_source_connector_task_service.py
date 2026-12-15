"""Tests for background-task composition of already-governed application workflows."""

from unittest.mock import Mock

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
    registry = object()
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
    expected = object()
    registry = object()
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
