"""APScheduler jobs that enqueue connector and identity-resolution work into RabbitMQ."""

from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Protocol

from apscheduler.schedulers.blocking import BlockingScheduler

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
    except Exception:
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


def build_source_connector_scheduler(
    *,
    source_ids: tuple[EntityId, ...],
    health_task: HealthTaskDispatcher,
    discovery_task: DiscoveryTaskDispatcher,
    settings: SourceAutomationSettings,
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
            seconds=settings.discovery_interval_seconds,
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
            + timedelta(seconds=settings.initial_discovery_delay_seconds),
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
    return scheduler


__all__ = [
    "DiscoveryTaskDispatcher",
    "HealthTaskDispatcher",
    "MatchResolutionAcquisitionTaskDispatcher",
    "MatchResolutionTaskDispatcher",
    "JobHistoryDispatchObserver",
    "build_source_connector_scheduler",
]
