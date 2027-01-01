"""Tests for periodic health/discovery scheduling without starting a scheduler thread."""

from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import UUID

import pytest

from opportunity_agent.configuration import SourceAutomationSettings
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.scheduling.source_connector_scheduler import (
    build_source_connector_scheduler,
)


def test_scheduler_creates_immediate_health_and_delayed_discovery_jobs() -> None:
    source_id = new_entity_id()
    health_task = Mock()
    discovery_task = Mock()
    now = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    settings = SourceAutomationSettings(
        health_interval_seconds=600,
        discovery_interval_seconds=900,
        initial_discovery_delay_seconds=45,
        discovery_purpose="opportunity_discovery",
        discovery_limit=12,
        misfire_grace_seconds=90,
    )

    scheduler = build_source_connector_scheduler(
        source_ids=(source_id,),
        health_task=health_task,
        discovery_task=discovery_task,
        settings=settings,
        now=now,
    )

    assert len(scheduler.get_jobs()) == 2
    health_job = scheduler.get_job(f"source-health-{source_id}")
    discovery_job = scheduler.get_job(f"source-discovery-{source_id}")
    assert health_job is not None
    assert discovery_job is not None
    assert health_job.next_run_time == now
    assert discovery_job.next_run_time == now + timedelta(seconds=45)
    assert health_job.trigger.interval.total_seconds() == 600
    assert discovery_job.trigger.interval.total_seconds() == 900
    assert health_job.max_instances == 1
    assert discovery_job.coalesce is True

    health_job.func(*health_job.args)
    health_task.send.assert_called_once()
    health_args = health_task.send.call_args.args
    assert health_args[0] == str(source_id)
    assert len(health_args[1]) == 36

    discovery_job.func(*discovery_job.args)
    discovery_task.send.assert_called_once()
    args = discovery_task.send.call_args.args
    assert args[:3] == (str(source_id), "opportunity_discovery", 12)
    assert len(args[3]) == 36  # A fresh UUIDv7 job ID is generated for each delivery.


def test_scheduler_creates_two_jobs_per_source() -> None:
    source_ids = (new_entity_id(), new_entity_id(), new_entity_id())

    scheduler = build_source_connector_scheduler(
        source_ids=source_ids,
        health_task=Mock(),
        discovery_task=Mock(),
        settings=SourceAutomationSettings(),
    )

    assert len(scheduler.get_jobs()) == 2 * len(source_ids)
    assert len({job.id for job in scheduler.get_jobs()}) == 2 * len(source_ids)


def test_scheduler_rejects_empty_source_allowlist() -> None:
    with pytest.raises(ValueError, match="At least one source connector"):
        build_source_connector_scheduler(
            source_ids=(),
            health_task=Mock(),
            discovery_task=Mock(),
            settings=SourceAutomationSettings(),
        )


def test_scheduler_rejects_naive_reference_time() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        build_source_connector_scheduler(
            source_ids=(new_entity_id(),),
            health_task=Mock(),
            discovery_task=Mock(),
            settings=SourceAutomationSettings(),
            now=datetime(2026, 12, 15, 12, 0),
        )


def test_scheduler_adds_opt_in_match_resolution_job() -> None:
    match_resolution_task = Mock()
    now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
    settings = SourceAutomationSettings(
        match_resolution_interval_seconds=300,
        match_resolution_limit=40,
    )

    scheduler = build_source_connector_scheduler(
        source_ids=(new_entity_id(),),
        health_task=Mock(),
        discovery_task=Mock(),
        match_resolution_task=match_resolution_task,
        settings=settings,
        now=now,
    )

    job = scheduler.get_job("match-resolution-reevaluation")
    assert job is not None
    assert job.next_run_time == now
    assert job.trigger.interval.total_seconds() == 300
    assert job.args[1] == 40
    assert job.max_instances == 1
    assert job.coalesce is True

    job.func(*job.args)
    match_resolution_task.send.assert_called_once()
    resolution_args = match_resolution_task.send.call_args.args
    assert resolution_args[0] == 40
    assert len(resolution_args[1]) == 36


def test_scheduler_can_run_match_resolution_without_configured_sources() -> None:
    match_resolution_task = Mock()
    now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)

    scheduler = build_source_connector_scheduler(
        source_ids=(),
        health_task=Mock(),
        discovery_task=Mock(),
        match_resolution_task=match_resolution_task,
        settings=SourceAutomationSettings(match_resolution_interval_seconds=600),
        now=now,
    )

    jobs = scheduler.get_jobs()
    assert len(jobs) == 1
    assert jobs[0].id == "match-resolution-reevaluation"
    assert jobs[0].args[1] == 50


def test_scheduler_requires_resolution_dispatcher_when_schedule_is_enabled() -> None:
    with pytest.raises(ValueError, match="dispatcher is required"):
        build_source_connector_scheduler(
            source_ids=(new_entity_id(),),
            health_task=Mock(),
            discovery_task=Mock(),
            settings=SourceAutomationSettings(match_resolution_interval_seconds=300),
        )


def test_scheduler_adds_opt_in_match_resolution_acquisition_job() -> None:
    acquisition_task = Mock()
    now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)
    settings = SourceAutomationSettings(
        match_resolution_acquisition_interval_seconds=900,
        match_resolution_acquisition_limit=8,
    )

    scheduler = build_source_connector_scheduler(
        source_ids=(new_entity_id(),),
        health_task=Mock(),
        discovery_task=Mock(),
        match_resolution_acquisition_task=acquisition_task,
        settings=settings,
        now=now,
    )

    job = scheduler.get_job("match-resolution-evidence-acquisition")
    assert job is not None
    assert job.next_run_time == now
    assert job.trigger.interval.total_seconds() == 900
    assert job.args[1] == 8
    assert job.max_instances == 1
    assert job.coalesce is True

    job.func(*job.args)
    acquisition_task.send.assert_called_once()
    acquisition_args = acquisition_task.send.call_args.args
    assert acquisition_args[0] == 8
    assert len(acquisition_args[1]) == 36


def test_scheduler_can_run_acquisition_without_regular_source_jobs() -> None:
    acquisition_task = Mock()
    now = datetime(2026, 12, 26, 12, 0, tzinfo=UTC)

    scheduler = build_source_connector_scheduler(
        source_ids=(),
        health_task=Mock(),
        discovery_task=Mock(),
        match_resolution_acquisition_task=acquisition_task,
        settings=SourceAutomationSettings(match_resolution_acquisition_interval_seconds=600),
        now=now,
    )

    jobs = scheduler.get_jobs()
    assert len(jobs) == 1
    assert jobs[0].id == "match-resolution-evidence-acquisition"
    assert jobs[0].args[1] == 10


def test_scheduler_requires_acquisition_dispatcher_when_schedule_is_enabled() -> None:
    with pytest.raises(ValueError, match="acquisition dispatcher is required"):
        build_source_connector_scheduler(
            source_ids=(new_entity_id(),),
            health_task=Mock(),
            discovery_task=Mock(),
            settings=SourceAutomationSettings(match_resolution_acquisition_interval_seconds=300),
        )


@pytest.mark.parametrize("empty_value", ["", "   "])
def test_empty_optional_schedule_environment_values_disable_the_jobs(
    monkeypatch: pytest.MonkeyPatch,
    empty_value: str,
) -> None:
    monkeypatch.setenv("SOURCE_AUTOMATION_MATCH_RESOLUTION_INTERVAL_SECONDS", empty_value)
    monkeypatch.setenv(
        "SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_INTERVAL_SECONDS", empty_value
    )

    settings = SourceAutomationSettings()

    assert settings.match_resolution_interval_seconds is None
    assert settings.match_resolution_acquisition_interval_seconds is None


def test_scheduler_can_enable_both_identity_jobs_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SOURCE_AUTOMATION_MATCH_RESOLUTION_INTERVAL_SECONDS", "600")
    monkeypatch.setenv("SOURCE_AUTOMATION_MATCH_RESOLUTION_LIMIT", "40")
    monkeypatch.setenv("SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_INTERVAL_SECONDS", "900")
    monkeypatch.setenv("SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_LIMIT", "7")

    settings = SourceAutomationSettings()
    resolution_task = Mock()
    acquisition_task = Mock()
    scheduler = build_source_connector_scheduler(
        source_ids=(),
        health_task=Mock(),
        discovery_task=Mock(),
        match_resolution_task=resolution_task,
        match_resolution_acquisition_task=acquisition_task,
        settings=settings,
        now=datetime(2026, 12, 27, 12, 0, tzinfo=UTC),
    )

    resolution_job = scheduler.get_job("match-resolution-reevaluation")
    acquisition_job = scheduler.get_job("match-resolution-evidence-acquisition")
    assert resolution_job is not None
    assert acquisition_job is not None
    assert resolution_job.trigger.interval.total_seconds() == 600
    assert resolution_job.args[1] == 40
    assert acquisition_job.trigger.interval.total_seconds() == 900
    assert acquisition_job.args[1] == 7


def test_every_scheduled_occurrence_gets_its_own_stable_job_id() -> None:
    source_id = new_entity_id()
    health_task = Mock()
    discovery_task = Mock()
    resolution_task = Mock()
    acquisition_task = Mock()
    settings = SourceAutomationSettings(
        initial_discovery_delay_seconds=1,
        match_resolution_interval_seconds=300,
        match_resolution_acquisition_interval_seconds=600,
    )
    scheduler = build_source_connector_scheduler(
        source_ids=(source_id,),
        health_task=health_task,
        discovery_task=discovery_task,
        match_resolution_task=resolution_task,
        match_resolution_acquisition_task=acquisition_task,
        settings=settings,
        now=datetime(2026, 12, 30, 12, 0, tzinfo=UTC),
    )

    for job in scheduler.get_jobs():
        job.func(*job.args)

    dispatched_ids = [
        health_task.send.call_args.args[1],
        discovery_task.send.call_args.args[3],
        resolution_task.send.call_args.args[1],
        acquisition_task.send.call_args.args[1],
    ]
    assert len(set(dispatched_ids)) == 4
    assert all(str(UUID(job_id)) == job_id for job_id in dispatched_ids)


class RecordingJobHistoryObserver:
    """Test observer that records lifecycle calls in their execution order."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []

    def record_queued(self, **kwargs: object) -> None:
        self.calls.append(("queued", kwargs))

    def record_publish_failed(self, **kwargs: object) -> None:
        self.calls.append(("publish_failed", kwargs))

    def record_skipped(self, **kwargs: object) -> None:
        self.calls.append(("skipped", kwargs))


def test_scheduler_records_job_queued_before_publishing_same_job_id() -> None:
    from opportunity_agent.scheduling.source_connector_scheduler import _enqueue_discovery

    order: list[tuple[str, str]] = []
    observer = RecordingJobHistoryObserver()

    class Dispatcher:
        def send(self, source_id: str, purpose: str, limit: int, job_id: str) -> None:
            order.append(("published", job_id))

    original_record_queued = observer.record_queued

    def record_queued(**kwargs: object) -> None:
        original_record_queued(**kwargs)
        order.append(("queued", str(kwargs["job_id"])))

    observer.record_queued = record_queued  # type: ignore[method-assign]

    _enqueue_discovery(
        Dispatcher(),
        "source-1",
        "opportunity_discovery",
        10,
        observer,
    )

    assert [entry[0] for entry in order] == ["queued", "published"]
    assert order[0][1] == order[1][1]
    assert observer.calls[0][1]["job_type"] == "source_discovery"
    assert observer.calls[0][1]["operation"] == "discover"


def test_scheduler_records_publish_failure_then_reraises_original_error() -> None:
    from opportunity_agent.scheduling.source_connector_scheduler import _enqueue_health

    observer = RecordingJobHistoryObserver()
    source_id = "source-1"

    class FailingDispatcher:
        def send(self, source_id: str, job_id: str) -> None:
            raise RuntimeError("broker unavailable")

    with pytest.raises(RuntimeError, match="broker unavailable"):
        _enqueue_health(FailingDispatcher(), source_id, observer)

    assert [name for name, _ in observer.calls] == ["queued", "publish_failed"]
    queued = observer.calls[0][1]
    failed = observer.calls[1][1]
    assert queued["job_id"] == failed["job_id"]
    assert queued["job_type"] == failed["job_type"] == "source_health_check"
    assert failed["operation"] == "health"


def test_job_history_observer_failure_never_prevents_broker_publication() -> None:
    from opportunity_agent.scheduling.source_connector_scheduler import _enqueue_discovery

    published: list[str] = []

    class FailingObserver:
        def record_queued(self, **kwargs: object) -> None:
            raise RuntimeError("monitoring database unavailable")

        def record_publish_failed(self, **kwargs: object) -> None:
            raise RuntimeError("monitoring database unavailable")

        def record_skipped(self, **kwargs: object) -> None:
            raise RuntimeError("monitoring database unavailable")

    class Dispatcher:
        def send(self, source_id: str, purpose: str, limit: int, job_id: str) -> None:
            published.append(job_id)

    _enqueue_discovery(
        Dispatcher(),
        "source-1",
        "opportunity_discovery",
        10,
        FailingObserver(),  # type: ignore[arg-type]
    )

    assert len(published) == 1
    assert str(UUID(published[0])) == published[0]


def test_scheduler_records_misfires_and_max_instance_skips() -> None:
    from apscheduler.events import (
        EVENT_JOB_MAX_INSTANCES,
        EVENT_JOB_MISSED,
        JobExecutionEvent,
        JobSubmissionEvent,
    )

    from opportunity_agent.scheduling.source_connector_scheduler import (
        _record_skipped_scheduled_occurrences,
    )

    observer = RecordingJobHistoryObserver()
    source_id = str(new_entity_id())
    first_time = datetime(2026, 12, 30, 10, 0, tzinfo=UTC)
    second_time = first_time + timedelta(minutes=5)

    missed = JobExecutionEvent(
        EVENT_JOB_MISSED,
        f"source-health-{source_id}",
        "default",
        first_time,
    )
    max_instances = JobSubmissionEvent(
        EVENT_JOB_MAX_INSTANCES,
        f"source-discovery-{source_id}",
        "default",
        (first_time, second_time),
    )

    _record_skipped_scheduled_occurrences(missed, observer)
    _record_skipped_scheduled_occurrences(max_instances, observer)

    assert [name for name, _ in observer.calls] == ["skipped", "skipped", "skipped"]
    assert [call[1]["reason_code"] for call in observer.calls] == [
        "SCHEDULER_MISFIRE",
        "SCHEDULER_MAX_INSTANCES",
        "SCHEDULER_MAX_INSTANCES",
    ]
    assert all(call[1]["source_id"] == source_id for call in observer.calls)
    assert [call[1]["scheduled_at"] for call in observer.calls] == [
        first_time,
        first_time,
        second_time,
    ]


def test_unknown_scheduler_event_is_ignored_without_creating_a_job() -> None:
    from apscheduler.events import EVENT_JOB_MISSED, JobExecutionEvent

    from opportunity_agent.scheduling.source_connector_scheduler import (
        _record_skipped_scheduled_occurrences,
    )

    observer = RecordingJobHistoryObserver()
    event = JobExecutionEvent(
        EVENT_JOB_MISSED,
        "unexpected-scheduler-job",
        "default",
        datetime(2026, 12, 30, 10, 0, tzinfo=UTC),
    )

    _record_skipped_scheduled_occurrences(event, observer)

    assert observer.calls == []


def test_scheduler_creates_hourly_jobicy_status_refresh_job() -> None:
    source_id = new_entity_id()
    status_task = Mock()
    now = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
    settings = SourceAutomationSettings(
        jobicy_status_interval_seconds=3600,
        jobicy_status_initial_delay_seconds=3600,
    )

    scheduler = build_source_connector_scheduler(
        source_ids=(source_id,),
        health_task=Mock(),
        discovery_task=Mock(),
        jobicy_source_id=source_id,
        jobicy_status_task=status_task,
        settings=settings,
        now=now,
    )

    job = scheduler.get_job(f"jobicy-status-{source_id}")
    assert job is not None
    assert job.next_run_time == now + timedelta(seconds=3600)
    assert job.trigger.interval.total_seconds() == 3600
    assert job.max_instances == 1
    assert job.coalesce is True

    job.func(*job.args)
    status_task.send.assert_called_once()
    args = status_task.send.call_args.args
    assert args[0] == str(source_id)
    assert len(args[1]) == 36


def test_scheduler_rejects_jobicy_source_without_status_dispatcher() -> None:
    source_id = new_entity_id()
    with pytest.raises(ValueError, match="Jobicy status task dispatcher is required"):
        build_source_connector_scheduler(
            source_ids=(source_id,),
            health_task=Mock(),
            discovery_task=Mock(),
            jobicy_source_id=source_id,
            settings=SourceAutomationSettings(),
        )


def test_scheduler_rejects_jobicy_source_not_in_configured_allowlist() -> None:
    with pytest.raises(ValueError, match="must be included in source_ids"):
        build_source_connector_scheduler(
            source_ids=(new_entity_id(),),
            health_task=Mock(),
            discovery_task=Mock(),
            jobicy_source_id=new_entity_id(),
            jobicy_status_task=Mock(),
            settings=SourceAutomationSettings(),
        )


def test_remote_ok_discovery_is_hourly_and_staggered_after_health() -> None:
    source_id = new_entity_id()
    now = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
    settings = SourceAutomationSettings(
        remote_ok_discovery_interval_seconds=3600,
        remote_ok_discovery_initial_delay_seconds=3660,
    )
    scheduler = build_source_connector_scheduler(
        source_ids=(source_id,),
        health_task=Mock(),
        discovery_task=Mock(),
        remote_ok_source_id=source_id,
        settings=settings,
        now=now,
    )

    job = scheduler.get_job(f"source-discovery-{source_id}")
    assert job is not None
    assert job.next_run_time == now + timedelta(seconds=3660)
    assert job.trigger.interval.total_seconds() == 3600
    assert job.max_instances == 1
    assert job.coalesce is True


def test_scheduler_rejects_remote_ok_source_outside_configured_allowlist() -> None:
    with pytest.raises(ValueError, match="Remote OK source must be included in source_ids"):
        build_source_connector_scheduler(
            source_ids=(new_entity_id(),),
            health_task=Mock(),
            discovery_task=Mock(),
            remote_ok_source_id=new_entity_id(),
            settings=SourceAutomationSettings(),
        )


def test_himalayas_source_uses_four_hour_discovery_cadence() -> None:
    source_id = new_entity_id()
    now = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
    settings = SourceAutomationSettings(
        discovery_interval_seconds=1800,
        initial_discovery_delay_seconds=60,
        himalayas_discovery_interval_seconds=14400,
        himalayas_discovery_initial_delay_seconds=300,
    )

    scheduler = build_source_connector_scheduler(
        source_ids=(source_id,),
        health_task=Mock(),
        discovery_task=Mock(),
        settings=settings,
        himalayas_source_id=source_id,
        himalayas_status_task=Mock(),
        now=now,
    )

    discovery_job = scheduler.get_job(f"source-discovery-{source_id}")
    assert discovery_job is not None
    assert discovery_job.trigger.interval.total_seconds() == 14400
    assert discovery_job.next_run_time == now + timedelta(seconds=300)


def test_scheduler_rejects_himalayas_source_outside_configured_allowlist() -> None:
    with pytest.raises(ValueError, match="Himalayas source must be included"):
        build_source_connector_scheduler(
            source_ids=(new_entity_id(),),
            health_task=Mock(),
            discovery_task=Mock(),
            settings=SourceAutomationSettings(),
            himalayas_source_id=new_entity_id(),
        )


def test_himalayas_status_refresh_is_scheduled_hourly() -> None:
    source_id = new_entity_id()
    status_task = Mock()
    now = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
    settings = SourceAutomationSettings(
        himalayas_status_interval_seconds=3600,
        himalayas_status_initial_delay_seconds=900,
    )

    scheduler = build_source_connector_scheduler(
        source_ids=(source_id,),
        health_task=Mock(),
        discovery_task=Mock(),
        settings=settings,
        himalayas_source_id=source_id,
        himalayas_status_task=status_task,
        now=now,
    )

    status_job = scheduler.get_job(f"himalayas-status-{source_id}")
    assert status_job is not None
    assert status_job.trigger.interval.total_seconds() == 3600
    assert status_job.next_run_time == now + timedelta(seconds=900)
    status_job.func(*status_job.args)
    status_task.send.assert_called_once()
    assert status_task.send.call_args.args[0] == str(source_id)


def test_himalayas_scheduler_requires_status_dispatcher_when_enabled() -> None:
    source_id = new_entity_id()
    with pytest.raises(ValueError, match="Himalayas status task dispatcher"):
        build_source_connector_scheduler(
            source_ids=(source_id,),
            health_task=Mock(),
            discovery_task=Mock(),
            settings=SourceAutomationSettings(),
            himalayas_source_id=source_id,
        )
