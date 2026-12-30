"""Test-only Dramatiq worker bootstrap with a deterministic local source adapter."""

from __future__ import annotations

import asyncio
import fcntl
import hashlib
import os
from pathlib import Path
from uuid import UUID

from dramatiq.middleware.retries import Retries
from sqlalchemy import text
from tests.integration.messaging.test_stage_c_scholarship_pipeline_postgres import _source_item

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
    ConnectorDiscoveryResult,
    ConnectorPagination,
)
from opportunity_agent.connectors.static_source_connector_registry import (
    StaticSourceConnectorRegistry,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
    SourceOperation,
)
from opportunity_agent.messaging import actors
from opportunity_agent.messaging import worker as worker_app
from opportunity_agent.messaging.source_connector_task_service import (
    SourceConnectorTaskService as BaseSourceConnectorTaskService,
)
from opportunity_agent.persistence.errors import PersistenceConcurrencyConflict
from opportunity_agent.persistence.repositories.source_discovery_cursors import (
    SqlAlchemySourceDiscoveryCursorRepository,
)
from opportunity_agent.persistence.transactions.catalog_unit_of_work import (
    SqlAlchemyCatalogUnitOfWork,
)


def _next_attempt_number(path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        handle.seek(0)
        try:
            attempt = int(handle.read().strip()) + 1
        except ValueError:
            attempt = 1
        handle.seek(0)
        handle.truncate()
        handle.write(str(attempt))
        handle.flush()
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    return attempt


def _read_attempt_number(path: Path) -> int:
    try:
        with path.open("r", encoding="utf-8") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_SH)
            value = handle.read().strip()
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        return int(value)
    except FileNotFoundError, ValueError:
        return 0


def _record_cursor_event(event: str) -> None:
    configured = os.environ.get("STAGE_C_TEST_CURSOR_EVENT_FILE")
    if configured is None:
        return
    descriptor = os.open(configured, os.O_CREAT | os.O_WRONLY | os.O_APPEND, 0o600)
    try:
        os.write(descriptor, f"{event}\n".encode())
    finally:
        os.close(descriptor)


class ControlledDramatiqConnector:
    """Fake Grants.gov-shaped source; first attempt fails after ingestion to exercise retry."""

    connector_id = "grants-gov-api-v1"
    access_method = SourceAccessMethod.OFFICIAL_API
    content_type = "application/json"
    supports_keyword_discovery = True
    health_operation = SourceOperation.DISCOVER
    health_purpose = "opportunity_discovery"
    discovery_required_operations = (SourceOperation.FETCH_DETAILS,)
    _query_fingerprint = hashlib.sha256(b"stage-c-dramatiq-controlled-query").hexdigest()

    def __init__(self, source_id: EntityId) -> None:
        self._source_id = source_id

    @property
    def source_id(self) -> EntityId:
        return self._source_id

    def discovery_cursor_key(self, request: ConnectorDiscoveryRequest) -> str:
        return self._query_fingerprint

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        attempt_file = Path(os.environ["STAGE_C_TEST_ATTEMPT_FILE"])
        attempt = _next_attempt_number(attempt_file)
        barrier_target = int(os.environ.get("STAGE_C_TEST_WAIT_FOR_DELIVERIES", "0"))
        if barrier_target > 0:
            deadline = asyncio.get_running_loop().time() + 20
            while (  # noqa: ASYNC110 - cross-thread, cross-event-loop file barrier
                asyncio.get_running_loop().time() < deadline
                and _read_attempt_number(attempt_file) < barrier_target
            ):
                await asyncio.sleep(0.025)
            if _read_attempt_number(attempt_file) < barrier_target:
                raise RuntimeError("Concurrent delivery barrier timed out.")

        item = _source_item(
            self._source_id,
            external_id="stage-c-dramatiq-retry-publication-001",
            opportunity_number="STAGE-C-DRAMATIQ-RETRY-001",
        )
        # Attempt one intentionally returns a mismatched query fingerprint. The
        # task fails only after ingestion, extraction, validation, dedup and projection
        # have completed; Dramatiq must retry the same message. Attempt two is valid.
        page_query = (
            self._query_fingerprint
            if os.environ.get("STAGE_C_TEST_VALID_PAGINATION_ALWAYS") == "1"
            else "b" * 64
            if attempt == 1
            else self._query_fingerprint
        )
        advance_cursor = os.environ.get("STAGE_C_TEST_PAGINATION_ADVANCE") == "1"
        pagination = ConnectorPagination(
            query_fingerprint=page_query,
            expected_start_record_num=request.start_record_num,
            page_start_record_num=request.start_record_num,
            next_start_record_num=request.start_record_num + 1 if advance_cursor else 0,
            total_results=2 if advance_cursor else 1,
            page_size=1,
            page_fingerprint=hashlib.sha256(b"stage-c-dramatiq-retry-publication-001").hexdigest(),
        )
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=item.retrieved_at,
            content_type=self.content_type,
            bytes_received=len(item.snippet or ""),
            items=(item,),
            pagination=pagination,
        )

    async def aclose(self) -> None:
        return None


class CrashAfterPipelineTaskService(BaseSourceConnectorTaskService):
    """Pause after durable Stage C work but before the discovery cursor advances."""

    async def _extract_source_item_assertions(self, **kwargs) -> None:
        await super()._extract_source_item_assertions(**kwargs)
        if os.environ.get("STAGE_C_TEST_PAUSE_AFTER_PIPELINE") != "1":
            return
        marker = Path(os.environ["STAGE_C_TEST_PAUSE_MARKER_FILE"])
        await asyncio.to_thread(marker.write_text, "pipeline-persisted-before-cursor\n")
        await asyncio.sleep(300)


class ControlledDramatiqSourceSettings:
    """Replace the operator connector allowlist only inside this test worker process."""

    def create_registry(self, *, source_id: UUID | None = None) -> StaticSourceConnectorRegistry:
        configured_id = EntityId(UUID(os.environ["STAGE_C_TEST_SOURCE_ID"]))
        if source_id is not None and source_id != configured_id:
            return StaticSourceConnectorRegistry(())
        return StaticSourceConnectorRegistry((ControlledDramatiqConnector(configured_id),))


# The production actor stays unchanged; only its settings factory is replaced in
# this isolated worker process. The producer and normal application use no patch.
actors.SourceConnectorSettings = ControlledDramatiqSourceSettings  # type: ignore[assignment]
actors.SourceConnectorTaskService = CrashAfterPipelineTaskService  # type: ignore[assignment]

_original_catalog_commit = SqlAlchemyCatalogUnitOfWork.commit


async def _controlled_catalog_commit(self) -> None:  # type: ignore[no-untyped-def]
    """Pause after flushing canonical rows but before the PostgreSQL commit."""
    if os.environ.get("STAGE_C_TEST_PAUSE_IN_TRANSACTION") == "1":
        session = self._session
        if session is not None:
            result = await session.execute(
                text(
                    "SELECT pg_backend_pid(), txid_current(), "
                    "(SELECT count(*) FROM canonical_opportunities)"
                )
            )
            backend_pid, transaction_id, canonical_count = result.one()
            if canonical_count > 0:
                marker = Path(os.environ["STAGE_C_TEST_TRANSACTION_MARKER_FILE"])
                await asyncio.to_thread(
                    marker.write_text,
                    f"{backend_pid},{transaction_id},{canonical_count}\n",
                )
                # The test driver kills this worker while its PostgreSQL transaction is open.
                await asyncio.sleep(300)
    await _original_catalog_commit(self)


SqlAlchemyCatalogUnitOfWork.commit = _controlled_catalog_commit  # type: ignore[method-assign]

_original_cursor_advance = SqlAlchemySourceDiscoveryCursorRepository.advance


async def _recording_cursor_advance(self, cursor, *, expected_start_record_num: int) -> None:
    try:
        await _original_cursor_advance(
            self,
            cursor,
            expected_start_record_num=expected_start_record_num,
        )
    except PersistenceConcurrencyConflict:
        _record_cursor_event("conflict")
        raise
    else:
        _record_cursor_event("advanced")


SqlAlchemySourceDiscoveryCursorRepository.advance = _recording_cursor_advance  # type: ignore[method-assign]
for middleware in worker_app.broker.middleware:
    if isinstance(middleware, Retries):
        middleware.min_backoff = 100
        middleware.max_backoff = 1_000
