"""Dramatiq actors for health-check and source-discovery tasks.

This module is imported only after ``messaging.worker`` has configured the RabbitMQ
broker. Each message creates and closes its own async database/HTTP resources so that
Dramatiq worker threads never share asyncio-bound clients across event loops.
"""

from __future__ import annotations

import asyncio
import logging
from collections import Counter
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from time import perf_counter
from typing import TypeGuard, cast
from uuid import UUID

import dramatiq

from opportunity_agent.application.contracts.commands import (
    ReevaluateReadyMatchResolutionCasesCommand,
)
from opportunity_agent.application.contracts.job_history import (
    JobEventType,
    JobExecutionEvent,
    JobStatus,
    JSONScalar,
    JSONValue,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound, SourceUsageDenied
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.application.use_cases.source_item_matching import (
    EvaluateOpportunityMatchCandidate,
    ReevaluateReadyMatchResolutionCases,
)
from opportunity_agent.configuration import SourceConnectorSettings, WorkerRuntimeSettings
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.integrations.edx_course_catalog_metadata_extractor import (
    EdXCourseCatalogMetadataExtractor,
)
from opportunity_agent.integrations.eu_funding_tenders_metadata_extractor import (
    EUFundingTendersMetadataExtractor,
)
from opportunity_agent.integrations.grants_gov_metadata_extractor import (
    GrantsGovMetadataExtractor,
)
from opportunity_agent.integrations.himalayas_metadata_extractor import (
    HimalayasMetadataExtractor,
)
from opportunity_agent.integrations.leboursier_metadata_extractor import (
    LeBoursierMetadataExtractor,
)
from opportunity_agent.integrations.rss_opportunity_metadata_extractor import (
    RssOpportunityMetadataExtractor,
)
from opportunity_agent.messaging.source_connector_task_service import SourceConnectorTaskService
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.repositories.job_history import (
    SqlAlchemyJobHistoryRepository,
)
from opportunity_agent.persistence.transactions.catalog_unit_of_work import (
    SqlAlchemyCatalogUnitOfWork,
)
from opportunity_agent.persistence.transactions.matching_unit_of_work import (
    SqlAlchemyMatchingUnitOfWork,
)
from opportunity_agent.persistence.transactions.source_assertion_unit_of_work import (
    SqlAlchemySourceAssertionUnitOfWork,
)

logger = logging.getLogger(__name__)


async def _persist_job_event(event: JobExecutionEvent) -> None:
    """Persist one event in a short independent PostgreSQL transaction."""
    runtime_settings = WorkerRuntimeSettings()
    engine = create_postgres_async_engine(
        runtime_settings.require_database_url(),
        pool_settings=runtime_settings.create_pool_settings(),
    )
    try:
        session_factory = create_async_session_factory(engine)
        async with session_factory() as session, session.begin():
            await SqlAlchemyJobHistoryRepository(session).append(event)
    finally:
        await engine.dispose()


def _record_job_event(
    *,
    job_id: EntityId,
    job_type: str,
    event_type: JobEventType,
    status: JobStatus,
    occurred_at: datetime,
    component: str,
    operation: str,
    source_id: EntityId | None = None,
    duration_ms: int | None = None,
    error_code: str | None = None,
    error_category: str | None = None,
    details: dict[str, JSONValue] | None = None,
) -> None:
    """Emit best-effort operational history without failing the business task."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        pass
    else:
        logger.warning(
            "Skipped synchronous job-history persistence inside an active event loop.",
            extra={"job_id": str(job_id), "event_type": event_type.value},
        )
        return
    try:
        event = JobExecutionEvent(
            event_id=new_entity_id(),
            job_id=job_id,
            job_type=job_type,
            event_type=event_type,
            occurred_at=occurred_at,
            component=component,
            operation=operation,
            status=status,
            trigger="rabbitmq",
            source_id=source_id,
            duration_ms=duration_ms,
            error_code=error_code,
            error_category=error_category,
            details=details or {},
        )
        asyncio.run(_persist_job_event(event))
    except Exception as error:  # Observability must never break the business worker.
        logger.warning(
            "Could not persist an operational job-history event.",
            extra={
                "job_id": str(job_id),
                "event_type": event_type.value,
                "error_type": type(error).__name__,
            },
        )


def _is_json_scalar(value: object) -> TypeGuard[JSONScalar]:
    """Narrow worker result values to scalar JSON metadata only."""
    return type(value) in (str, int, float, bool, type(None))


def _job_result_details(result: dict[str, object]) -> dict[str, JSONValue]:
    """Keep only bounded scalar counters from a worker result; discard all payloads."""
    allowed = {
        "discovered",
        "ready_case_count",
        "processed_case_count",
        "resolved_case_count",
        "superseded_case_count",
        "waiting_case_count",
        "blocked_decision_count",
        "ambiguous_source_case_count",
        "waiting_cases",
        "attempts_reserved",
        "completed",
        "checked",
        "active",
        "closed",
    }
    details: dict[str, JSONValue] = {}
    for key, value in result.items():
        if key in allowed and _is_json_scalar(value):
            details[key] = value

    persisted = result.get("persisted")
    if isinstance(persisted, Mapping):
        persisted_counts = cast(Mapping[str, object], persisted)
        counts = [value for value in persisted_counts.values() if type(value) is int and value >= 0]
        if counts:
            details["persisted_total"] = sum(counts)
    return details


def _run_tracked_job(
    *,
    job_id: str | None,
    job_type: str,
    operation: str,
    source_id: str | None,
    task: Callable[[], dict[str, object]],
) -> dict[str, object]:
    """Wrap one worker attempt in start/terminal events while preserving bounded retries."""
    parsed_job_id = (
        _parse_entity_id(job_id, field_name="job_id") if job_id is not None else new_entity_id()
    )
    parsed_source_id = (
        _parse_entity_id(source_id, field_name="source_id") if source_id is not None else None
    )
    started_at = datetime.now(UTC)
    started_clock = perf_counter()
    _record_job_event(
        job_id=parsed_job_id,
        job_type=job_type,
        event_type=JobEventType.STARTED,
        status=JobStatus.RUNNING,
        occurred_at=started_at,
        component="dramatiq-worker",
        operation=operation,
        source_id=parsed_source_id,
    )
    try:
        result = task()
    except Exception:
        finished_at = datetime.now(UTC)
        _record_job_event(
            job_id=parsed_job_id,
            job_type=job_type,
            event_type=JobEventType.FAILED,
            status=JobStatus.FAILED,
            occurred_at=finished_at,
            component="dramatiq-worker",
            operation=operation,
            source_id=parsed_source_id,
            duration_ms=max(0, int((perf_counter() - started_clock) * 1000)),
            error_code="UNEXPECTED_WORKER_ERROR",
            error_category="unexpected",
        )
        raise

    finished_at = datetime.now(UTC)
    result_status = result.get("status")
    if result_status == "completed":
        event_type = JobEventType.SUCCEEDED
        status = JobStatus.SUCCEEDED
        error_code = None
        error_category = None
    elif result_status == "connector_failure":
        event_type = JobEventType.FAILED
        status = JobStatus.FAILED
        reason = result.get("reason")
        error_code = reason if isinstance(reason, str) else "CONNECTOR_FAILURE"
        error_category = "connector"
    elif result_status in {"denied", "not_configured"}:
        event_type = JobEventType.WARNING
        status = JobStatus.CANCELLED
        reason = result.get("reason")
        error_code = reason if isinstance(reason, str) else str(result_status).upper()
        error_category = "governance" if result_status == "denied" else "configuration"
    else:
        event_type = JobEventType.WARNING
        status = JobStatus.UNKNOWN
        error_code = "UNKNOWN_WORKER_RESULT"
        error_category = "result"

    _record_job_event(
        job_id=parsed_job_id,
        job_type=job_type,
        event_type=event_type,
        status=status,
        occurred_at=finished_at,
        component="dramatiq-worker",
        operation=operation,
        source_id=parsed_source_id,
        duration_ms=max(0, int((perf_counter() - started_clock) * 1000)),
        error_code=error_code,
        error_category=error_category,
        details=_job_result_details(result),
    )
    return result


def _parse_entity_id(value: str, *, field_name: str) -> EntityId:
    """Reject malformed task identifiers before creating database/network resources."""
    try:
        parsed = UUID(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field_name} must be a UUID.") from error
    return EntityId(parsed)


async def _execute_task(
    *,
    source_id: EntityId,
    operation: str,
    purpose: str = "opportunity_discovery",
    limit: int = 25,
    job_id: EntityId | None = None,
    keyword: str | None = None,
) -> dict[str, object]:
    """Create isolated resources, execute one governed workflow and always close them."""
    runtime_settings = WorkerRuntimeSettings()
    database_url = runtime_settings.require_database_url()
    connector_settings = SourceConnectorSettings()
    registry = connector_settings.create_registry(source_id=source_id)
    engine = None
    try:
        # Do not open a database connection or send HTTP for a source outside the allowlist.
        registry.get(source_id)
        engine = create_postgres_async_engine(
            database_url,
            pool_settings=runtime_settings.create_pool_settings(),
        )
        service = SourceConnectorTaskService(registry, create_async_session_factory(engine))
        if operation == "health":
            await service.check_health(source_id)
            return {"status": "completed", "source_id": str(source_id)}
        if operation == "jobicy_status_sync":
            return cast(dict[str, object], await service.sync_jobicy_listing_statuses(source_id))
        if operation == "himalayas_status_sync":
            return cast(dict[str, object], await service.sync_himalayas_listing_statuses(source_id))
        if operation == "discover":
            assert job_id is not None
            result = await service.discover(
                source_id=source_id,
                purpose=purpose,
                job_id=job_id,
                limit=limit,
                keyword=keyword,
            )
            dispositions = Counter(item.disposition.value for item in result.persisted_items)
            return {
                "status": "completed",
                "source_id": str(source_id),
                "discovered": len(result.discovery.items),
                "persisted": dict(dispositions),
            }
        raise ValueError("Unsupported source connector task operation.")
    finally:
        try:
            await registry.aclose()
        finally:
            if engine is not None:
                await engine.dispose()


def _run_task(
    *,
    source_id: str,
    operation: str,
    purpose: str = "opportunity_discovery",
    limit: int = 25,
    job_id: str | None = None,
    keyword: str | None = None,
) -> dict[str, object]:
    """Run one isolated asyncio task and classify expected governance/connector outcomes."""
    parsed_source_id = _parse_entity_id(source_id, field_name="source_id")
    parsed_job_id = _parse_entity_id(job_id, field_name="job_id") if job_id is not None else None
    try:
        return asyncio.run(
            _execute_task(
                source_id=parsed_source_id,
                operation=operation,
                purpose=purpose,
                limit=limit,
                job_id=parsed_job_id,
                keyword=keyword,
            )
        )
    except ApplicationResourceNotFound as error:
        logger.warning(
            "Source connector task skipped because the source is not configured.",
            extra={"source_id": source_id, "error_code": error.code},
        )
        return {"status": "not_configured", "source_id": source_id}
    except SourceUsageDenied as error:
        logger.info(
            "Source connector task skipped by current governance policy.",
            extra={"source_id": source_id, "error_code": error.code},
        )
        return {"status": "denied", "source_id": source_id, "reason": error.code}
    except SourceConnectorFailure as error:
        logger.warning(
            "Source connector task ended with a recorded transport failure.",
            extra={
                "source_id": source_id,
                "error_code": error.code,
                "operational_status": error.operational_status.value,
            },
        )
        return {"status": "connector_failure", "source_id": source_id, "reason": error.code}


async def _execute_match_resolution_evidence_acquisition(limit: int) -> dict[str, object]:
    """Run one bounded acquisition pass through configured, governance-controlled sources."""
    runtime_settings = WorkerRuntimeSettings()
    database_url = runtime_settings.require_database_url()
    registry = SourceConnectorSettings().create_registry()
    engine = None
    try:
        engine = create_postgres_async_engine(
            database_url,
            pool_settings=runtime_settings.create_pool_settings(),
        )
        service = SourceConnectorTaskService(registry, create_async_session_factory(engine))
        result = await service.acquire_waiting_match_resolution_evidence(limit=limit)
        summary: dict[str, object] = {"status": "completed", **result}
        logger.info(
            "Completed scheduled complementary identity-evidence acquisition.",
            extra=summary,
        )
        return summary
    finally:
        try:
            await registry.aclose()
        finally:
            if engine is not None:
                await engine.dispose()


def _run_match_resolution_evidence_acquisition(limit: int) -> dict[str, object]:
    """Run the acquisition actor in an isolated event loop with a bounded batch."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Evidence acquisition limit must be between 1 and 100.")
    return asyncio.run(_execute_match_resolution_evidence_acquisition(limit))


async def _execute_match_resolution_reevaluation(limit: int) -> dict[str, object]:
    """Drain durable ready cases using PostgreSQL evidence only; never open source clients."""
    runtime_settings = WorkerRuntimeSettings()
    database_url = runtime_settings.require_database_url()
    engine = create_postgres_async_engine(
        database_url,
        pool_settings=runtime_settings.create_pool_settings(),
    )
    try:
        session_factory = create_async_session_factory(engine)
        workflow = ReevaluateReadyMatchResolutionCases(
            matching_unit_of_work_factory=lambda: SqlAlchemyMatchingUnitOfWork(session_factory),
            catalog_unit_of_work_factory=lambda: SqlAlchemyCatalogUnitOfWork(session_factory),
            evaluator_factory=lambda: EvaluateOpportunityMatchCandidate(
                catalog_unit_of_work=SqlAlchemyCatalogUnitOfWork(session_factory),
                source_assertion_unit_of_work=SqlAlchemySourceAssertionUnitOfWork(session_factory),
                assertion_extractors={
                    "edx-course-catalog-api-v1": EdXCourseCatalogMetadataExtractor(),
                    "grants-gov-api-v1": GrantsGovMetadataExtractor(),
                    "eu-funding-tenders-api-v1": EUFundingTendersMetadataExtractor(),
                    "rss-atom-feed-v1": RssOpportunityMetadataExtractor(),
                    "leboursier-catalogue-web-v1": LeBoursierMetadataExtractor(),
                    "himalayas-remote-jobs-public-api-v1": HimalayasMetadataExtractor(),
                },
            ),
        )
        result = await workflow.execute(ReevaluateReadyMatchResolutionCasesCommand(limit=limit))
        summary: dict[str, object] = {
            "status": "completed",
            "ready_case_count": result.ready_case_count,
            "processed_case_count": result.processed_case_count,
            "resolved_case_count": result.resolved_case_count,
            "superseded_case_count": result.superseded_case_count,
            "waiting_case_count": result.waiting_case_count,
            "blocked_decision_count": result.blocked_decision_count,
            "ambiguous_source_case_count": result.ambiguous_source_case_count,
        }
        logger.info(
            "Completed scheduled evidence-ready identity case re-evaluation.",
            extra=summary,
        )
        return summary
    finally:
        await engine.dispose()


def _run_match_resolution_reevaluation(limit: int) -> dict[str, object]:
    """Run a database-only resolution pass in its own worker event loop."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Match-resolution re-evaluation limit must be between 1 and 100.")
    return asyncio.run(_execute_match_resolution_reevaluation(limit))


@dramatiq.actor(  # pyright: ignore[reportUnknownMemberType]
    queue_name="source-connectors", max_retries=2, time_limit=180_000
)
def reevaluate_ready_match_resolution_cases(
    limit: int = 50,
    job_id: str | None = None,
) -> None:
    """Drain ready identity cases without invoking discovery or external HTTP sources."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Match-resolution re-evaluation limit must be between 1 and 100.")
    _run_tracked_job(
        job_id=job_id,
        job_type="match_resolution_reevaluation",
        operation="reevaluate_ready_cases",
        source_id=None,
        task=lambda: _run_match_resolution_reevaluation(limit),
    )


@dramatiq.actor(  # pyright: ignore[reportUnknownMemberType]
    queue_name="source-connectors", max_retries=2, time_limit=180_000
)
def acquire_waiting_match_resolution_evidence(
    limit: int = 10,
    job_id: str | None = None,
) -> None:
    """Acquire additional evidence only from configured keyword-capable connectors."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Evidence acquisition limit must be between 1 and 100.")
    _run_tracked_job(
        job_id=job_id,
        job_type="match_resolution_evidence_acquisition",
        operation="acquire_waiting_evidence",
        source_id=None,
        task=lambda: _run_match_resolution_evidence_acquisition(limit),
    )


@dramatiq.actor(  # pyright: ignore[reportUnknownMemberType]
    queue_name="source-connectors", max_retries=2, time_limit=180_000
)
def check_source_connector_health(source_id: str, job_id: str | None = None) -> None:
    """Run one source health probe under its adapter-declared approved permission."""
    _run_tracked_job(
        job_id=job_id,
        job_type="source_health_check",
        operation="health",
        source_id=source_id,
        task=lambda: _run_task(source_id=source_id, operation="health"),
    )


@dramatiq.actor(  # pyright: ignore[reportUnknownMemberType]
    queue_name="source-connectors", max_retries=2, time_limit=180_000
)
def sync_jobicy_listing_statuses(source_id: str, job_id: str | None = None) -> None:
    """Refresh Jobicy active/closed/unknown states under source governance."""
    _run_tracked_job(
        job_id=job_id,
        job_type="jobicy_listing_status_sync",
        operation="sync_listing_status",
        source_id=source_id,
        task=lambda: _run_task(source_id=source_id, operation="jobicy_status_sync"),
    )


@dramatiq.actor(  # pyright: ignore[reportUnknownMemberType]
    queue_name="source-connectors", max_retries=2, time_limit=900_000
)
def sync_himalayas_listing_statuses(source_id: str, job_id: str | None = None) -> None:
    """Refresh Himalayas active/closed states under the approved source scope."""
    _run_tracked_job(
        job_id=job_id,
        job_type="himalayas_listing_status_sync",
        operation="sync_listing_status",
        source_id=source_id,
        task=lambda: _run_task(source_id=source_id, operation="himalayas_status_sync"),
    )


@dramatiq.actor(  # pyright: ignore[reportUnknownMemberType]
    queue_name="source-connectors", max_retries=2, time_limit=180_000
)
def discover_source_items(
    source_id: str,
    purpose: str,
    limit: int,
    job_id: str,
    keyword: str | None = None,
) -> None:
    """Run one bounded discovery; the workflow requires ENABLED and STORE_CONTENT."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Discovery limit must be between 1 and 100.")
    if not purpose.strip() or purpose.strip() == "*":
        raise ValueError("Discovery purpose must be explicit.")
    _run_tracked_job(
        job_id=job_id,
        job_type="source_discovery",
        operation="discover",
        source_id=source_id,
        task=lambda: _run_task(
            source_id=source_id,
            operation="discover",
            purpose=purpose,
            limit=limit,
            job_id=job_id,
            keyword=keyword,
        ),
    )


__all__ = [
    "acquire_waiting_match_resolution_evidence",
    "check_source_connector_health",
    "discover_source_items",
    "sync_jobicy_listing_statuses",
    "sync_himalayas_listing_statuses",
    "reevaluate_ready_match_resolution_cases",
]
