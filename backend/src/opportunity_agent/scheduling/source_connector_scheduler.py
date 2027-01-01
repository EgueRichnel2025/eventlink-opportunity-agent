"""APScheduler jobs that enqueue connector and identity-resolution work into RabbitMQ."""

from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Protocol, cast
from uuid import UUID

from apscheduler.events import EVENT_JOB_MAX_INSTANCES, EVENT_JOB_MISSED
from apscheduler.schedulers.blocking import BlockingScheduler
from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode

from opportunity_agent.configuration import SourceAutomationSettings
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id


class HealthTaskDispatcher(Protocol):
    """Health actor signature required by the scheduler."""

    def send(self, source_id: str, job_id: str) -> object:
        """Publish one source health-check message."""
        ...


class DiscoveryTaskDispatcher(Protocol):
    """Discovery actor signature required by the scheduler."""

    def send(self, source_id: str, purpose: str, limit: int, job_id: str) -> object:
        """Publish one bounded source-discovery message."""
        ...


class JobicyStatusTaskDispatcher(Protocol):
    """Provider-status actor signature required by the scheduler."""

    def send(self, source_id: str, job_id: str) -> object:
        """Publish one bounded Jobicy listing-status synchronization message."""
        ...


class HimalayasStatusTaskDispatcher(Protocol):
    """Himalayas listing-status actor signature required by the scheduler."""

    def send(self, source_id: str, job_id: str) -> object:
        """Publish one bounded Himalayas listing-status synchronization message."""
        ...


class MatchResolutionTaskDispatcher(Protocol):
    """Identity-resolution actor signature required by the scheduler."""

    def send(self, limit: int, job_id: str) -> object:
        """Publish one bounded ready-case re-evaluation message."""
        ...


class MatchResolutionAcquisitionTaskDispatcher(Protocol):
    """Complementary evidence acquisition actor signature required by the scheduler."""

    def send(self, limit: int, job_id: str) -> object:
        """Publish one bounded waiting-case evidence acquisition message."""
        ...


class JobHistoryDispatchObserver(Protocol):
    """Best-effort lifecycle observer for one scheduled task occurrence."""

    def record_queued(
        self,
        *,
        job_id: str,
        job_type: str,
        operation: str,
        source_id: str | None,
    ) -> None:
        """Persist the QUEUED event before the broker publication is attempted."""
        ...

    def record_publish_failed(
        self,
        *,
        job_id: str,
        job_type: str,
        operation: str,
        source_id: str | None,
    ) -> None:
        """Persist a terminal failure when the broker rejects the publication."""
        ...

    def record_skipped(
        self,
        *,
        job_type: str,
        operation: str,
        source_id: str | None,
        scheduled_at: datetime,
        reason_code: str,
    ) -> None:
        """Persist one scheduled occurrence APScheduler did not execute."""
        ...


def _publish_scheduled_job(
    *,
    publish: Callable[[str], object],
    observer: JobHistoryDispatchObserver | None,
    job_type: str,
    operation: str,
    source_id: str | None,
) -> None:
    """Assign one occurrence ID, record QUEUED, then publish the same ID to RabbitMQ."""
    job_id = str(new_entity_id())
    tracer = trace.get_tracer("opportunity_agent.scheduler")
    with tracer.start_as_current_span(
        "scheduler.dispatch",
        kind=SpanKind.PRODUCER,
        attributes={
            "app.component": "scheduler",
            "app.operation": operation,
            "app.job_type": job_type,
            "app.job_id": job_id,
            "messaging.system": "rabbitmq",
            "messaging.destination.name": "source-connectors",
        },
    ) as span:
        if source_id is not None:
            span.set_attribute("app.source_id", source_id)
        if observer is not None:
            # The operational history is best-effort; never prevent scheduled work.
            with suppress(Exception):
                observer.record_queued(
                    job_id=job_id,
                    job_type=job_type,
                    operation=operation,
                    source_id=source_id,
                )
        try:
            publish(job_id)
            span.set_attribute("app.outcome", "success")
        except Exception as error:
            span.set_attribute("app.outcome", "error")
            span.set_attribute("error.type", type(error).__name__)
            span.set_status(Status(StatusCode.ERROR))
            if observer is not None:
                with suppress(Exception):
                    observer.record_publish_failed(
                        job_id=job_id,
                        job_type=job_type,
                        operation=operation,
                        source_id=source_id,
                    )
            raise


def _enqueue_health(
    task: HealthTaskDispatcher,
    source_id: str,
    observer: JobHistoryDispatchObserver | None = None,
) -> None:
    """Publish one health occurrence, recording its queued state before dispatch."""
    _publish_scheduled_job(
        publish=lambda job_id: task.send(source_id, job_id),
        observer=observer,
        job_type="source_health_check",
        operation="health",
        source_id=source_id,
    )


def _enqueue_jobicy_status_sync(
    task: JobicyStatusTaskDispatcher,
    source_id: str,
    observer: JobHistoryDispatchObserver | None = None,
) -> None:
    """Publish one scheduled Jobicy status refresh with a durable job identity."""
    _publish_scheduled_job(
        publish=lambda job_id: task.send(source_id, job_id),
        observer=observer,
        job_type="jobicy_listing_status_sync",
        operation="sync_listing_status",
        source_id=source_id,
    )


def _enqueue_himalayas_status_sync(
    task: HimalayasStatusTaskDispatcher,
    source_id: str,
    observer: JobHistoryDispatchObserver | None = None,
) -> None:
    """Publish one scheduled Himalayas status refresh with durable job identity."""
    _publish_scheduled_job(
        publish=lambda job_id: task.send(source_id, job_id),
        observer=observer,
        job_type="himalayas_listing_status_sync",
        operation="sync_listing_status",
        source_id=source_id,
    )


def _enqueue_match_resolution(
    task: MatchResolutionTaskDispatcher,
    limit: int,
    observer: JobHistoryDispatchObserver | None = None,
) -> None:
    """Publish one identity re-evaluation occurrence with a stable execution ID."""
    _publish_scheduled_job(
        publish=lambda job_id: task.send(limit, job_id),
        observer=observer,
        job_type="match_resolution_reevaluation",
        operation="reevaluate_ready_cases",
        source_id=None,
    )


def _enqueue_match_resolution_acquisition(
    task: MatchResolutionAcquisitionTaskDispatcher,
    limit: int,
    observer: JobHistoryDispatchObserver | None = None,
) -> None:
    """Publish one evidence acquisition occurrence with a stable execution ID."""
    _publish_scheduled_job(
        publish=lambda job_id: task.send(limit, job_id),
        observer=observer,
        job_type="match_resolution_evidence_acquisition",
        operation="acquire_waiting_evidence",
        source_id=None,
    )


def _enqueue_discovery(
    task: DiscoveryTaskDispatcher,
    source_id: str,
    purpose: str,
    limit: int,
    observer: JobHistoryDispatchObserver | None = None,
) -> None:
    """Publish one bounded discovery after recording its stable queued job ID."""
    _publish_scheduled_job(
        publish=lambda job_id: task.send(source_id, purpose, limit, job_id),
        observer=observer,
        job_type="source_discovery",
        operation="discover",
        source_id=source_id,
    )


def _scheduled_job_context(scheduler_job_id: str) -> tuple[str, str, str | None] | None:
    """Map a stable APScheduler ID to finite Job History dimensions."""
    if scheduler_job_id.startswith("source-health-"):
        source_id = scheduler_job_id.removeprefix("source-health-")
        try:
            UUID(source_id)
        except ValueError:
            return None
        return "source_health_check", "health", source_id
    if scheduler_job_id.startswith("source-discovery-"):
        source_id = scheduler_job_id.removeprefix("source-discovery-")
        try:
            UUID(source_id)
        except ValueError:
            return None
        return "source_discovery", "discover", source_id
    if scheduler_job_id.startswith("himalayas-status-"):
        source_id = scheduler_job_id.removeprefix("himalayas-status-")
        try:
            UUID(source_id)
        except ValueError:
            return None
        return "himalayas_listing_status_sync", "sync_listing_status", source_id
    if scheduler_job_id.startswith("jobicy-status-"):
        source_id = scheduler_job_id.removeprefix("jobicy-status-")
        try:
            UUID(source_id)
        except ValueError:
            return None
        return "jobicy_listing_status_sync", "sync_listing_status", source_id
    if scheduler_job_id == "match-resolution-reevaluation":
        return "match_resolution_reevaluation", "reevaluate_ready_cases", None
    if scheduler_job_id == "match-resolution-evidence-acquisition":
        return "match_resolution_evidence_acquisition", "acquire_waiting_evidence", None
    return None


def _record_skipped_scheduled_occurrences(
    event: object,
    observer: JobHistoryDispatchObserver | None,
) -> None:
    """Record APScheduler misfires and max-instance skips as expired job occurrences."""
    if observer is None:
        return
    event_code = cast(int | None, getattr(event, "code", None))
    scheduler_job_id = getattr(event, "job_id", None)
    if not isinstance(scheduler_job_id, str):
        return
    context = _scheduled_job_context(scheduler_job_id)
    if context is None:
        return
    job_type, operation, source_id = context
    if event_code == EVENT_JOB_MISSED:
        scheduled_at = getattr(event, "scheduled_run_time", None)
        if not isinstance(scheduled_at, datetime):
            return
        scheduled_run_times = (scheduled_at,)
        reason_code = "SCHEDULER_MISFIRE"
    elif event_code == EVENT_JOB_MAX_INSTANCES:
        values = cast(object, getattr(event, "scheduled_run_times", None))
        if not isinstance(values, (list, tuple)):
            return
        scheduled_values = cast(list[object] | tuple[object, ...], values)
        scheduled_run_times = tuple(item for item in scheduled_values if isinstance(item, datetime))
        reason_code = "SCHEDULER_MAX_INSTANCES"
    else:
        return
    for scheduled_at in scheduled_run_times:
        with suppress(Exception):
            observer.record_skipped(
                job_type=job_type,
                operation=operation,
                source_id=source_id,
                scheduled_at=scheduled_at,
                reason_code=reason_code,
            )


def build_source_connector_scheduler(
    *,
    source_ids: tuple[EntityId, ...],
    health_task: HealthTaskDispatcher,
    discovery_task: DiscoveryTaskDispatcher,
    settings: SourceAutomationSettings,
    jobicy_source_id: EntityId | None = None,
    remote_ok_source_id: EntityId | None = None,
    himalayas_source_id: EntityId | None = None,
    himalayas_status_task: HimalayasStatusTaskDispatcher | None = None,
    jobicy_status_task: JobicyStatusTaskDispatcher | None = None,
    match_resolution_task: MatchResolutionTaskDispatcher | None = None,
    match_resolution_acquisition_task: MatchResolutionAcquisitionTaskDispatcher | None = None,
    job_history_dispatch_observer: JobHistoryDispatchObserver | None = None,
    now: datetime | None = None,
) -> BlockingScheduler:
    """Build (but do not start) the standalone scheduler for configured source IDs.

    Health probes are due immediately. Discovery starts only after a configurable
    delay so that an initial health result can be recorded first. All actual I/O and
    governance checks execute in Dramatiq workers, not in the scheduler process.
    """
    if (
        not source_ids
        and settings.match_resolution_interval_seconds is None
        and settings.match_resolution_acquisition_interval_seconds is None
    ):
        raise ValueError(
            "At least one source connector must be configured unless a match-resolution "
            "schedule is enabled."
        )
    if jobicy_source_id is not None and jobicy_status_task is None:
        raise ValueError(
            "A Jobicy status task dispatcher is required when a Jobicy source is configured."
        )
    if jobicy_source_id is not None and jobicy_source_id not in source_ids:
        raise ValueError("The configured Jobicy source must be included in source_ids.")
    if remote_ok_source_id is not None and remote_ok_source_id not in source_ids:
        raise ValueError("The configured Remote OK source must be included in source_ids.")
    if himalayas_source_id is not None and himalayas_source_id not in source_ids:
        raise ValueError("The configured Himalayas source must be included in source_ids.")
    if himalayas_source_id is not None and himalayas_status_task is None:
        raise ValueError("A Himalayas status task dispatcher is required when enabled.")
    if settings.match_resolution_interval_seconds is not None and match_resolution_task is None:
        raise ValueError(
            "A match-resolution task dispatcher is required when its schedule is enabled."
        )
    if (
        settings.match_resolution_acquisition_interval_seconds is not None
        and match_resolution_acquisition_task is None
    ):
        raise ValueError(
            "A match-resolution acquisition dispatcher is required when its schedule is enabled."
        )
    scheduled_at = now or datetime.now(UTC)
    if scheduled_at.tzinfo is None or scheduled_at.utcoffset() is None:
        raise ValueError("Scheduler reference time must be timezone-aware.")

    scheduler = BlockingScheduler(timezone=UTC)
    for source_id in source_ids:
        source_key = str(source_id)
        scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
            _enqueue_health,
            trigger="interval",
            seconds=settings.health_interval_seconds,
            args=(health_task, source_key, job_history_dispatch_observer),
            id=f"source-health-{source_key}",
            name=f"Health check for source {source_key}",
            next_run_time=scheduled_at,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=settings.misfire_grace_seconds,
            replace_existing=True,
        )
        scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
            _enqueue_discovery,
            trigger="interval",
            seconds=(
                settings.jobicy_discovery_interval_seconds
                if source_id == jobicy_source_id
                else settings.remote_ok_discovery_interval_seconds
                if source_id == remote_ok_source_id
                else settings.himalayas_discovery_interval_seconds
                if source_id == himalayas_source_id
                else settings.discovery_interval_seconds
            ),
            args=(
                discovery_task,
                source_key,
                settings.discovery_purpose,
                settings.discovery_limit,
                job_history_dispatch_observer,
            ),
            id=f"source-discovery-{source_key}",
            name=f"Discover opportunities for source {source_key}",
            next_run_time=scheduled_at
            + timedelta(
                seconds=(
                    settings.jobicy_discovery_initial_delay_seconds
                    if source_id == jobicy_source_id
                    else settings.remote_ok_discovery_initial_delay_seconds
                    if source_id == remote_ok_source_id
                    else settings.himalayas_discovery_initial_delay_seconds
                    if source_id == himalayas_source_id
                    else settings.initial_discovery_delay_seconds
                )
            ),
            max_instances=1,
            coalesce=True,
            misfire_grace_time=settings.misfire_grace_seconds,
            replace_existing=True,
        )
    if jobicy_source_id is not None:
        assert jobicy_status_task is not None
        source_key = str(jobicy_source_id)
        scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
            _enqueue_jobicy_status_sync,
            trigger="interval",
            seconds=settings.jobicy_status_interval_seconds,
            args=(jobicy_status_task, source_key, job_history_dispatch_observer),
            id=f"jobicy-status-{source_key}",
            name=f"Synchronize Jobicy listing statuses for source {source_key}",
            next_run_time=scheduled_at
            + timedelta(seconds=settings.jobicy_status_initial_delay_seconds),
            max_instances=1,
            coalesce=True,
            misfire_grace_time=settings.misfire_grace_seconds,
            replace_existing=True,
        )
    if himalayas_source_id is not None:
        assert himalayas_status_task is not None
        source_key = str(himalayas_source_id)
        scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
            _enqueue_himalayas_status_sync,
            trigger="interval",
            seconds=settings.himalayas_status_interval_seconds,
            args=(himalayas_status_task, source_key, job_history_dispatch_observer),
            id=f"himalayas-status-{source_key}",
            name=f"Synchronize Himalayas listing statuses for source {source_key}",
            next_run_time=scheduled_at
            + timedelta(seconds=settings.himalayas_status_initial_delay_seconds),
            max_instances=1,
            coalesce=True,
            misfire_grace_time=settings.misfire_grace_seconds,
            replace_existing=True,
        )
    if settings.match_resolution_interval_seconds is not None:
        assert match_resolution_task is not None
        scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
            _enqueue_match_resolution,
            trigger="interval",
            seconds=settings.match_resolution_interval_seconds,
            args=(
                match_resolution_task,
                settings.match_resolution_limit,
                job_history_dispatch_observer,
            ),
            id="match-resolution-reevaluation",
            name="Re-evaluate evidence-ready identity cases",
            next_run_time=scheduled_at,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=settings.misfire_grace_seconds,
            replace_existing=True,
        )
    if settings.match_resolution_acquisition_interval_seconds is not None:
        assert match_resolution_acquisition_task is not None
        scheduler.add_job(  # pyright: ignore[reportUnknownMemberType]
            _enqueue_match_resolution_acquisition,
            trigger="interval",
            seconds=settings.match_resolution_acquisition_interval_seconds,
            args=(
                match_resolution_acquisition_task,
                settings.match_resolution_acquisition_limit,
                job_history_dispatch_observer,
            ),
            id="match-resolution-evidence-acquisition",
            name="Acquire complementary identity evidence",
            next_run_time=scheduled_at,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=settings.misfire_grace_seconds,
            replace_existing=True,
        )
    if job_history_dispatch_observer is not None:

        def observe_skipped_occurrence(event: object) -> None:
            _record_skipped_scheduled_occurrences(event, job_history_dispatch_observer)

        scheduler.add_listener(  # pyright: ignore[reportUnknownMemberType]
            observe_skipped_occurrence,
            EVENT_JOB_MISSED | EVENT_JOB_MAX_INSTANCES,
        )
    return scheduler


__all__ = [
    "DiscoveryTaskDispatcher",
    "HealthTaskDispatcher",
    "JobicyStatusTaskDispatcher",
    "HimalayasStatusTaskDispatcher",
    "MatchResolutionAcquisitionTaskDispatcher",
    "MatchResolutionTaskDispatcher",
    "JobHistoryDispatchObserver",
    "build_source_connector_scheduler",
]
