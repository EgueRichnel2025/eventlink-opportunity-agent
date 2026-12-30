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

from opportunity_agent.application.contracts.commands import (
    ReevaluateReadyMatchResolutionCasesCommand,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound, SourceUsageDenied
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.application.use_cases.source_item_matching import (
    EvaluateOpportunityMatchCandidate,
    ReevaluateReadyMatchResolutionCases,
)
from opportunity_agent.configuration import SourceConnectorSettings, WorkerRuntimeSettings
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.eu_funding_tenders_metadata_extractor import (
    EUFundingTendersMetadataExtractor,
)
from opportunity_agent.integrations.grants_gov_metadata_extractor import (
    GrantsGovMetadataExtractor,
)
from opportunity_agent.integrations.rss_opportunity_metadata_extractor import (
    RssOpportunityMetadataExtractor,
)
from opportunity_agent.messaging.source_connector_task_service import SourceConnectorTaskService
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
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
                    "grants-gov-api-v1": GrantsGovMetadataExtractor(),
                    "eu-funding-tenders-api-v1": EUFundingTendersMetadataExtractor(),
                    "rss-atom-feed-v1": RssOpportunityMetadataExtractor(),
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
def reevaluate_ready_match_resolution_cases(limit: int = 50) -> None:
    """Drain ready identity cases without invoking discovery or external HTTP sources."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Match-resolution re-evaluation limit must be between 1 and 100.")
    _run_match_resolution_reevaluation(limit)


@dramatiq.actor(  # pyright: ignore[reportUnknownMemberType]
    queue_name="source-connectors", max_retries=2, time_limit=180_000
)
def acquire_waiting_match_resolution_evidence(limit: int = 10) -> None:
    """Acquire additional evidence only from configured keyword-capable connectors."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Evidence acquisition limit must be between 1 and 100.")
    _run_match_resolution_evidence_acquisition(limit)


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


__all__ = [
    "acquire_waiting_match_resolution_evidence",
    "check_source_connector_health",
    "discover_source_items",
    "reevaluate_ready_match_resolution_cases",
]
