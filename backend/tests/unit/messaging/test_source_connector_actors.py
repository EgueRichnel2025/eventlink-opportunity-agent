"""Tests for Dramatiq actor declarations and safe expected task outcomes."""

from importlib import import_module
from uuid import uuid4

import pytest

from opportunity_agent.application.errors import ApplicationResourceNotFound, SourceUsageDenied
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.configuration import MessagingSettings
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)
from opportunity_agent.messaging.rabbitmq import configure_rabbitmq_broker


@pytest.fixture(scope="module")
def actors_module():
    """Configure a non-contacted test broker before importing actor declarations."""
    configure_rabbitmq_broker(
        MessagingSettings(url="amqp://worker:placeholder@rabbit.example.test:5672/eventlink")
    )
    return import_module("opportunity_agent.messaging.actors")


def test_actor_declarations_use_dedicated_queue_and_bounded_retries(actors_module) -> None:
    health = actors_module.check_source_connector_health
    discovery = actors_module.discover_source_items
    reevaluate = actors_module.reevaluate_ready_match_resolution_cases
    acquisition = actors_module.acquire_waiting_match_resolution_evidence

    assert health.queue_name == "source-connectors"
    assert reevaluate.queue_name == "source-connectors"
    assert reevaluate.options["max_retries"] == 2
    assert reevaluate.options["time_limit"] == 180_000
    assert discovery.queue_name == "source-connectors"
    assert health.options["max_retries"] == 2
    assert discovery.options["time_limit"] == 180_000
    assert acquisition.queue_name == "source-connectors"
    assert acquisition.options["max_retries"] == 2
    assert acquisition.options["time_limit"] == 180_000


def test_actor_rejects_malformed_source_or_job_ids_before_runtime_setup(actors_module) -> None:
    with pytest.raises(ValueError, match="source_id must be a UUID"):
        actors_module.check_source_connector_health.fn("not-a-uuid")

    with pytest.raises(ValueError, match="job_id must be a UUID"):
        actors_module.discover_source_items.fn(
            str(uuid4()), "opportunity_discovery", 10, "not-a-uuid"
        )


def test_discovery_actor_validates_limit_and_purpose_before_dispatch(
    actors_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    def run_task(**kwargs):
        calls.append(kwargs)
        return {"status": "completed", "source_id": kwargs["source_id"]}

    recorded_events: list[dict[str, object]] = []
    monkeypatch.setattr(
        actors_module,
        "_record_job_event",
        lambda **kwargs: recorded_events.append(kwargs),
    )
    monkeypatch.setattr(actors_module, "_run_task", run_task)
    source_id = str(uuid4())
    job_id = str(uuid4())

    with pytest.raises(ValueError, match="Discovery limit"):
        actors_module.discover_source_items.fn(source_id, "opportunity_discovery", 101, job_id)
    with pytest.raises(ValueError, match="purpose must be explicit"):
        actors_module.discover_source_items.fn(source_id, "*", 10, job_id)

    result = actors_module.discover_source_items.fn(
        source_id, " opportunity_discovery ", 10, job_id
    )
    assert result is None
    assert calls == [
        {
            "source_id": source_id,
            "operation": "discover",
            "purpose": " opportunity_discovery ",
            "limit": 10,
            "job_id": job_id,
            "keyword": None,
        }
    ]
    assert [event["event_type"] for event in recorded_events] == [
        actors_module.JobEventType.STARTED,
        actors_module.JobEventType.SUCCEEDED,
    ]
    assert {event["job_id"] for event in recorded_events} == {
        actors_module._parse_entity_id(job_id, field_name="job_id")
    }


def test_expected_task_denials_and_connector_failures_do_not_trigger_queue_retries(
    actors_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    source_id = str(uuid4())

    async def missing_source(**kwargs):
        raise ApplicationResourceNotFound("source connector configuration", source_id)

    monkeypatch.setattr(actors_module, "_execute_task", missing_source)
    assert actors_module._run_task(source_id=source_id, operation="health")["status"] == (
        "not_configured"
    )

    async def denied(**kwargs):
        from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
            UsageDenialReason,
        )

        raise SourceUsageDenied(source_id, UsageDenialReason.GOVERNANCE_NOT_APPROVED)

    monkeypatch.setattr(actors_module, "_execute_task", denied)
    assert actors_module._run_task(source_id=source_id, operation="health")["status"] == ("denied")

    async def connector_failed(**kwargs):
        raise SourceConnectorFailure(
            code="FEED_UNAVAILABLE",
            operational_status=OperationalStatus.UNAVAILABLE,
        )

    monkeypatch.setattr(actors_module, "_execute_task", connector_failed)
    result = actors_module._run_task(source_id=source_id, operation="health")
    assert result == {
        "status": "connector_failure",
        "source_id": source_id,
        "reason": "FEED_UNAVAILABLE",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_workflow", [False, True])
async def test_worker_runtime_closes_http_and_database_resources_on_every_exit(
    actors_module,
    monkeypatch: pytest.MonkeyPatch,
    fail_workflow: bool,
) -> None:
    from opportunity_agent.domain.shared.identifiers import new_entity_id

    source_id = new_entity_id()
    lifecycle = {"registry_closed": False, "engine_disposed": False, "resolved_source": None}

    class FakeRegistry:
        def get(self, requested_source_id):
            lifecycle["resolved_source"] = requested_source_id
            return object()

        async def aclose(self):
            lifecycle["registry_closed"] = True

    registry = FakeRegistry()

    class FakeConnectorSettings:
        def create_registry(self, *, source_id):
            assert source_id == source_id_expected
            return registry

    source_id_expected = source_id

    class FakeRuntimeSettings:
        def require_database_url(self):
            return "postgresql+psycopg://worker:test@db.example.test/eventlink"

        def create_pool_settings(self):
            return object()

    class FakeEngine:
        async def dispose(self):
            lifecycle["engine_disposed"] = True

    engine = FakeEngine()

    class FakeService:
        async def check_health(self, requested_source_id):
            assert requested_source_id == source_id
            if fail_workflow:
                raise RuntimeError("simulated database failure")

    monkeypatch.setattr(actors_module, "WorkerRuntimeSettings", FakeRuntimeSettings)
    monkeypatch.setattr(actors_module, "SourceConnectorSettings", FakeConnectorSettings)
    monkeypatch.setattr(
        actors_module,
        "create_postgres_async_engine",
        lambda database_url, *, pool_settings: engine,
    )
    monkeypatch.setattr(
        actors_module,
        "create_async_session_factory",
        lambda received_engine: object(),
    )
    monkeypatch.setattr(
        actors_module,
        "SourceConnectorTaskService",
        lambda received_registry, session_factory: FakeService(),
    )

    if fail_workflow:
        with pytest.raises(RuntimeError, match="simulated database failure"):
            await actors_module._execute_task(source_id=source_id, operation="health")
    else:
        result = await actors_module._execute_task(source_id=source_id, operation="health")
        assert result == {"status": "completed", "source_id": str(source_id)}

    assert lifecycle["resolved_source"] == source_id
    assert lifecycle["registry_closed"] is True
    assert lifecycle["engine_disposed"] is True


def test_match_resolution_actor_validates_batch_limit_before_runtime_setup(
    actors_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []
    monkeypatch.setattr(
        actors_module,
        "_run_match_resolution_reevaluation",
        lambda limit: calls.append(limit) or {"status": "completed"},
    )
    monkeypatch.setattr(actors_module, "_record_job_event", lambda **kwargs: None)
    actor = actors_module.reevaluate_ready_match_resolution_cases

    for invalid_limit in (0, 101, True):
        with pytest.raises(ValueError, match="between 1 and 100"):
            actor.fn(invalid_limit)

    actor.fn(40)
    assert calls == [40]


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_workflow", [False, True])
async def test_scheduled_reevaluation_uses_only_database_and_closes_engine(
    actors_module,
    monkeypatch: pytest.MonkeyPatch,
    fail_workflow: bool,
) -> None:
    lifecycle = {"engine_disposed": False, "received_limit": None}

    class FakeRuntimeSettings:
        def require_database_url(self):
            return "postgresql+psycopg://worker:test@db.example.test/eventlink"

        def create_pool_settings(self):
            return object()

    class FakeEngine:
        async def dispose(self):
            lifecycle["engine_disposed"] = True

    engine = FakeEngine()
    session_factory = object()

    class FakeResult:
        ready_case_count = 3
        processed_case_count = 2
        resolved_case_count = 1
        superseded_case_count = 0
        waiting_case_count = 1
        blocked_decision_count = 0
        ambiguous_source_case_count = 1

    class FakeWorkflow:
        def __init__(
            self,
            *,
            matching_unit_of_work_factory,
            catalog_unit_of_work_factory,
            evaluator_factory,
        ):
            lifecycle["matching_uow"] = matching_unit_of_work_factory()
            lifecycle["catalog_uow"] = catalog_unit_of_work_factory()
            lifecycle["evaluator"] = evaluator_factory()

        async def execute(self, command):
            lifecycle["received_limit"] = command.limit
            if fail_workflow:
                raise RuntimeError("simulated database processing failure")
            return FakeResult()

    monkeypatch.setattr(actors_module, "WorkerRuntimeSettings", FakeRuntimeSettings)
    monkeypatch.setattr(actors_module, "create_postgres_async_engine", lambda *a, **k: engine)
    monkeypatch.setattr(
        actors_module,
        "create_async_session_factory",
        lambda received_engine: session_factory,
    )
    monkeypatch.setattr(
        actors_module,
        "SqlAlchemyMatchingUnitOfWork",
        lambda received_factory: ("matching", received_factory),
    )
    monkeypatch.setattr(
        actors_module,
        "SqlAlchemyCatalogUnitOfWork",
        lambda received_factory: ("catalog", received_factory),
    )
    monkeypatch.setattr(
        actors_module,
        "SqlAlchemySourceAssertionUnitOfWork",
        lambda received_factory: ("assertions", received_factory),
    )

    class FakeEvaluator:
        def __init__(self, **kwargs):
            lifecycle["evaluator_kwargs"] = kwargs

    monkeypatch.setattr(actors_module, "EvaluateOpportunityMatchCandidate", FakeEvaluator)
    monkeypatch.setattr(actors_module, "ReevaluateReadyMatchResolutionCases", FakeWorkflow)

    def unexpected_source_setup(*args, **kwargs):
        raise AssertionError("Scheduled case re-evaluation must not configure source connectors.")

    monkeypatch.setattr(actors_module, "SourceConnectorSettings", unexpected_source_setup)
    monkeypatch.setattr(actors_module, "SourceConnectorTaskService", unexpected_source_setup)

    if fail_workflow:
        with pytest.raises(RuntimeError, match="simulated database processing failure"):
            await actors_module._execute_match_resolution_reevaluation(30)
    else:
        result = await actors_module._execute_match_resolution_reevaluation(30)
        assert result == {
            "status": "completed",
            "ready_case_count": 3,
            "processed_case_count": 2,
            "resolved_case_count": 1,
            "superseded_case_count": 0,
            "waiting_case_count": 1,
            "blocked_decision_count": 0,
            "ambiguous_source_case_count": 1,
        }

    assert lifecycle["received_limit"] == 30
    assert lifecycle["matching_uow"] == ("matching", session_factory)
    assert lifecycle["catalog_uow"] == ("catalog", session_factory)
    assert lifecycle["evaluator"] is not None
    assert set(lifecycle["evaluator_kwargs"]["assertion_extractors"]) == {
        "grants-gov-api-v1",
        "eu-funding-tenders-api-v1",
        "rss-atom-feed-v1",
        "leboursier-catalogue-web-v1",
        "himalayas-remote-jobs-public-api-v1",
        "edx-course-catalog-api-v1",
    }
    assert lifecycle["engine_disposed"] is True


def test_match_resolution_acquisition_actor_validates_batch_limit_before_runtime_setup(
    actors_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []
    monkeypatch.setattr(
        actors_module,
        "_run_match_resolution_evidence_acquisition",
        lambda limit: calls.append(limit) or {"status": "completed"},
    )
    monkeypatch.setattr(actors_module, "_record_job_event", lambda **kwargs: None)
    actor = actors_module.acquire_waiting_match_resolution_evidence

    for invalid_limit in (0, 101, True):
        with pytest.raises(ValueError, match="between 1 and 100"):
            actor.fn(invalid_limit)

    actor.fn(8)
    assert calls == [8]


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_workflow", [False, True])
async def test_scheduled_acquisition_closes_registry_and_database_resources(
    actors_module,
    monkeypatch: pytest.MonkeyPatch,
    fail_workflow: bool,
) -> None:
    lifecycle = {"registry_closed": False, "engine_disposed": False, "received_limit": None}

    class FakeRegistry:
        async def aclose(self):
            lifecycle["registry_closed"] = True

    registry = FakeRegistry()

    class FakeConnectorSettings:
        def create_registry(self):
            return registry

    class FakeRuntimeSettings:
        def require_database_url(self):
            return "postgresql+psycopg://worker:test@db.example.test/eventlink"

        def create_pool_settings(self):
            return object()

    class FakeEngine:
        async def dispose(self):
            lifecycle["engine_disposed"] = True

    engine = FakeEngine()

    class FakeService:
        async def acquire_waiting_match_resolution_evidence(self, *, limit):
            lifecycle["received_limit"] = limit
            if fail_workflow:
                raise RuntimeError("simulated acquisition failure")
            return {"waiting_cases": 2, "attempts_reserved": 1, "completed": 1}

    monkeypatch.setattr(actors_module, "WorkerRuntimeSettings", FakeRuntimeSettings)
    monkeypatch.setattr(actors_module, "SourceConnectorSettings", FakeConnectorSettings)
    monkeypatch.setattr(
        actors_module,
        "create_postgres_async_engine",
        lambda database_url, *, pool_settings: engine,
    )
    monkeypatch.setattr(
        actors_module,
        "create_async_session_factory",
        lambda received_engine: object(),
    )
    monkeypatch.setattr(
        actors_module,
        "SourceConnectorTaskService",
        lambda received_registry, session_factory: FakeService(),
    )

    if fail_workflow:
        with pytest.raises(RuntimeError, match="simulated acquisition failure"):
            await actors_module._execute_match_resolution_evidence_acquisition(6)
    else:
        result = await actors_module._execute_match_resolution_evidence_acquisition(6)
        assert result == {
            "status": "completed",
            "waiting_cases": 2,
            "attempts_reserved": 1,
            "completed": 1,
        }

    assert lifecycle == {
        "registry_closed": True,
        "engine_disposed": True,
        "received_limit": 6,
    }


@pytest.mark.asyncio
async def test_scheduled_acquisition_closes_registry_when_database_engine_creation_fails(
    actors_module,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lifecycle = {"registry_closed": False}

    class FakeRegistry:
        async def aclose(self):
            lifecycle["registry_closed"] = True

    registry = FakeRegistry()

    class FakeConnectorSettings:
        def create_registry(self):
            return registry

    class FakeRuntimeSettings:
        def require_database_url(self):
            return "postgresql+psycopg://worker:test@db.example.test/eventlink"

        def create_pool_settings(self):
            return object()

    def fail_engine_creation(database_url, *, pool_settings):
        raise RuntimeError("simulated PostgreSQL engine creation failure")

    monkeypatch.setattr(actors_module, "WorkerRuntimeSettings", FakeRuntimeSettings)
    monkeypatch.setattr(actors_module, "SourceConnectorSettings", FakeConnectorSettings)
    monkeypatch.setattr(
        actors_module,
        "create_postgres_async_engine",
        fail_engine_creation,
    )

    with pytest.raises(RuntimeError, match="engine creation failure"):
        await actors_module._execute_match_resolution_evidence_acquisition(4)

    assert lifecycle == {"registry_closed": True}
