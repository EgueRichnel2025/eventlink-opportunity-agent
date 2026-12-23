"""Dramatiq actors for health-check and source-discovery tasks.

This module is imported only after ``messaging.worker`` has configured the RabbitMQ
broker. Each message creates and closes its own async database/HTTP resources so that
Dramatiq worker threads never share asyncio-bound clients across event loops.
"""

from __future__ import annotations

import asyncio
import logging
from collections import Counter
from uuid import UUID

import dramatiq

from opportunity_agent.application.errors import ApplicationResourceNotFound, SourceUsageDenied
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.configuration import SourceConnectorSettings, WorkerRuntimeSettings
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.messaging.source_connector_task_service import SourceConnectorTaskService
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)

logger = logging.getLogger(__name__)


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


@dramatiq.actor(  # pyright: ignore[reportUnknownMemberType]
    queue_name="source-connectors", max_retries=2, time_limit=180_000
)
def check_source_connector_health(source_id: str) -> None:
    """Run one source health probe under its adapter-declared approved permission."""
    _run_task(source_id=source_id, operation="health")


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
    _run_task(
        source_id=source_id,
        operation="discover",
        purpose=purpose,
        limit=limit,
        job_id=job_id,
        keyword=keyword,
    )


__all__ = ["check_source_connector_health", "discover_source_items"]
