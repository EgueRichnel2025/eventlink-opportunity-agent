"""Refresh Prometheus job metrics from durable, low-cardinality PostgreSQL aggregates."""

import logging

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from opportunity_agent.application.contracts.job_history import JobEventType, JobStatus
from opportunity_agent.observability.metrics.api_metrics import ApiMetrics, normalize_job_type
from opportunity_agent.persistence.models.job_history import (
    JobExecutionEventModel,
    JobRunModel,
)

logger = logging.getLogger(__name__)


def _normalize_status(value: str) -> str:
    try:
        return JobStatus(value).value
    except ValueError:
        return JobStatus.UNKNOWN.value


def _normalize_event_type(value: str) -> str:
    try:
        return JobEventType(value).value
    except ValueError:
        return "other"


async def refresh_job_history_metrics(engine: AsyncEngine, metrics: ApiMetrics) -> None:
    """Update durable job aggregates without exporting IDs, URLs, or arbitrary labels.

    A failed metrics query is reported through a dedicated availability gauge and does
    not make the scrape endpoint unavailable. This is an observation-only query path.
    """
    metrics.job_runs.clear()
    metrics.job_backlog_oldest_age_seconds.clear()
    metrics.job_attempts.clear()
    metrics.job_average_duration_seconds.clear()
    metrics.job_execution_events.clear()
    metrics.job_history_database_available.set(0)

    try:
        async with engine.connect() as connection:
            run_counts = await connection.execute(
                select(
                    JobRunModel.job_type,
                    JobRunModel.status,
                    func.count(),
                ).group_by(JobRunModel.job_type, JobRunModel.status)
            )
            for job_type, status, count in run_counts:
                metrics.job_runs.labels(
                    job_type=normalize_job_type(job_type),
                    status=_normalize_status(status),
                ).set(int(count))

            backlog_ages = await connection.execute(
                select(
                    JobRunModel.job_type,
                    func.extract(
                        "epoch",
                        func.now() - func.min(JobRunModel.created_at),
                    ),
                )
                .where(JobRunModel.status.in_((JobStatus.QUEUED.value, JobStatus.WAITING.value)))
                .group_by(JobRunModel.job_type)
            )
            for job_type, age_seconds in backlog_ages:
                metrics.job_backlog_oldest_age_seconds.labels(
                    job_type=normalize_job_type(job_type)
                ).set(max(0.0, float(age_seconds or 0.0)))

            attempt_counts = await connection.execute(
                select(JobRunModel.job_type, func.sum(JobRunModel.attempt_count)).group_by(
                    JobRunModel.job_type
                )
            )
            for job_type, attempts in attempt_counts:
                metrics.job_attempts.labels(job_type=normalize_job_type(job_type)).set(
                    int(attempts or 0)
                )

            average_durations = await connection.execute(
                select(
                    JobRunModel.job_type,
                    func.avg(
                        func.extract(
                            "epoch",
                            JobRunModel.finished_at - JobRunModel.started_at,
                        )
                    ),
                )
                .where(
                    JobRunModel.started_at.is_not(None),
                    JobRunModel.finished_at.is_not(None),
                )
                .group_by(JobRunModel.job_type)
            )
            for job_type, duration_seconds in average_durations:
                metrics.job_average_duration_seconds.labels(
                    job_type=normalize_job_type(job_type)
                ).set(max(0.0, float(duration_seconds or 0.0)))

            event_counts = await connection.execute(
                select(
                    JobExecutionEventModel.job_type,
                    JobExecutionEventModel.event_type,
                    func.count(),
                ).group_by(
                    JobExecutionEventModel.job_type,
                    JobExecutionEventModel.event_type,
                )
            )
            for job_type, event_type, count in event_counts:
                metrics.job_execution_events.labels(
                    job_type=normalize_job_type(job_type),
                    event_type=_normalize_event_type(event_type),
                ).set(int(count))

        metrics.job_history_database_available.set(1)
    except SQLAlchemyError as error:
        logger.warning(
            "Could not refresh durable Job History metrics.",
            extra={"error_type": type(error).__name__},
        )


__all__ = ["refresh_job_history_metrics"]
