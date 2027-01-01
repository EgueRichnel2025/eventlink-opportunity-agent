"""Tests for standalone scheduler startup and its fail-closed configuration guard."""

import sys
from importlib import import_module
from types import ModuleType
from typing import Any

import pytest
from pydantic import ValidationError


@pytest.fixture
def runner_module(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Provide the runner with actor declarations that never contact RabbitMQ."""
    actors = ModuleType("opportunity_agent.messaging.actors")
    actors.acquire_waiting_match_resolution_evidence = object()
    actors.check_source_connector_health = object()
    actors.discover_source_items = object()
    actors.reevaluate_ready_match_resolution_cases = object()
    actors.sync_jobicy_listing_statuses = object()
    actors.sync_himalayas_listing_statuses = object()
    monkeypatch.setitem(sys.modules, actors.__name__, actors)
    module = import_module("opportunity_agent.scheduling.runner")

    class FakeHeartbeatReporter:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs
            self.started = False
            self.stopped = False

        def start(self) -> None:
            self.started = True

        def stop(self) -> None:
            self.stopped = True

    class FakeWorkerRuntimeSettings:
        def require_database_url(self) -> str:
            return "postgresql+psycopg://test:test@localhost/eventlink_test"

    monkeypatch.setattr(module, "ProcessHeartbeatReporter", FakeHeartbeatReporter)
    monkeypatch.setattr(module, "WorkerRuntimeSettings", FakeWorkerRuntimeSettings)
    return module


def test_runner_starts_identity_schedules_without_source_connectors(
    runner_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lifecycle: dict[str, Any] = {"registry_closed": False, "scheduler_started": False}
    captured: dict[str, Any] = {}

    class FakeRegistry:
        source_ids = ()

        async def aclose(self) -> None:
            lifecycle["registry_closed"] = True

    class FakeConnectorSettings:
        def create_registry(self) -> FakeRegistry:
            return FakeRegistry()

    class FakeScheduler:
        def start(self) -> None:
            lifecycle["scheduler_started"] = True

        def shutdown(self, *, wait: bool) -> None:
            lifecycle["scheduler_shutdown_wait"] = wait

    scheduler = FakeScheduler()

    def build_scheduler(**kwargs: Any) -> FakeScheduler:
        captured.update(kwargs)
        return scheduler

    monkeypatch.setattr(runner_module, "configure_rabbitmq_broker", lambda settings, **kwargs: None)
    monkeypatch.setattr(runner_module, "SourceConnectorSettings", FakeConnectorSettings)
    monkeypatch.setattr(runner_module, "build_source_connector_scheduler", build_scheduler)
    monkeypatch.setenv("SOURCE_AUTOMATION_MATCH_RESOLUTION_INTERVAL_SECONDS", "600")
    monkeypatch.setenv("SOURCE_AUTOMATION_MATCH_RESOLUTION_LIMIT", "35")
    monkeypatch.setenv(
        "SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_INTERVAL_SECONDS",
        "900",
    )
    monkeypatch.setenv("SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_LIMIT", "7")

    runner_module.main()

    assert lifecycle == {"registry_closed": True, "scheduler_started": True}
    assert captured["source_ids"] == ()
    assert captured["match_resolution_task"] is not None
    assert captured["match_resolution_acquisition_task"] is not None
    assert captured["settings"].match_resolution_interval_seconds == 600
    assert captured["settings"].match_resolution_limit == 35
    assert captured["settings"].match_resolution_acquisition_interval_seconds == 900
    assert captured["settings"].match_resolution_acquisition_limit == 7
    assert captured["himalayas_status_task"] is not None


def test_runner_refuses_empty_allowlist_without_an_identity_schedule(
    runner_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lifecycle = {"registry_closed": False}
    build_called = False

    class FakeRegistry:
        source_ids = ()

        async def aclose(self) -> None:
            lifecycle["registry_closed"] = True

    class FakeConnectorSettings:
        def create_registry(self) -> FakeRegistry:
            return FakeRegistry()

    def unexpected_build(**kwargs: Any) -> None:
        nonlocal build_called
        build_called = True

    monkeypatch.setattr(runner_module, "configure_rabbitmq_broker", lambda settings, **kwargs: None)
    monkeypatch.setattr(runner_module, "SourceConnectorSettings", FakeConnectorSettings)
    monkeypatch.setattr(runner_module, "build_source_connector_scheduler", unexpected_build)
    monkeypatch.delenv("SOURCE_AUTOMATION_MATCH_RESOLUTION_INTERVAL_SECONDS", raising=False)
    monkeypatch.delenv(
        "SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_INTERVAL_SECONDS",
        raising=False,
    )

    with pytest.raises(RuntimeError, match="enable a SOURCE_AUTOMATION_MATCH_RESOLUTION"):
        runner_module.main()

    assert lifecycle == {"registry_closed": True}
    assert build_called is False


def test_runner_closes_registry_when_schedule_configuration_is_invalid(
    runner_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lifecycle = {"registry_closed": False}

    class FakeRegistry:
        source_ids = ()

        async def aclose(self) -> None:
            lifecycle["registry_closed"] = True

    class FakeConnectorSettings:
        def create_registry(self) -> FakeRegistry:
            return FakeRegistry()

    monkeypatch.setattr(runner_module, "configure_rabbitmq_broker", lambda settings, **kwargs: None)
    monkeypatch.setattr(runner_module, "SourceConnectorSettings", FakeConnectorSettings)
    monkeypatch.setenv("SOURCE_AUTOMATION_MATCH_RESOLUTION_INTERVAL_SECONDS", "5")
    monkeypatch.delenv(
        "SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_INTERVAL_SECONDS",
        raising=False,
    )

    with pytest.raises(ValidationError):
        runner_module.main()

    assert lifecycle == {"registry_closed": True}


@pytest.mark.parametrize("stop_exception", [KeyboardInterrupt, SystemExit])
def test_runner_shuts_scheduler_down_after_process_stop(
    runner_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    stop_exception: type[BaseException],
) -> None:
    from opportunity_agent.domain.shared.identifiers import new_entity_id

    lifecycle = {"registry_closed": False, "scheduler_shutdown": False}

    class FakeRegistry:
        source_ids = (new_entity_id(),)

        async def aclose(self) -> None:
            lifecycle["registry_closed"] = True

    class FakeConnectorSettings:
        def create_registry(self) -> FakeRegistry:
            return FakeRegistry()

    class FakeScheduler:
        def start(self) -> None:
            raise stop_exception

        def shutdown(self, *, wait: bool) -> None:
            lifecycle["scheduler_shutdown"] = wait

    monkeypatch.setattr(runner_module, "configure_rabbitmq_broker", lambda settings, **kwargs: None)
    monkeypatch.setattr(runner_module, "SourceConnectorSettings", FakeConnectorSettings)
    monkeypatch.setattr(
        runner_module,
        "build_source_connector_scheduler",
        lambda **kwargs: FakeScheduler(),
    )

    runner_module.main()

    assert lifecycle == {"registry_closed": True, "scheduler_shutdown": True}
