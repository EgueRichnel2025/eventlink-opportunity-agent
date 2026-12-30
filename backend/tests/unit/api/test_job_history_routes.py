"""HTTP contract and authorization tests for owner-only operational Job History."""

from datetime import UTC, datetime

import httpx
import pytest

from opportunity_agent.api.app import create_app
from opportunity_agent.api.dependencies import get_authenticated_actor
from opportunity_agent.api.dependencies.job_history import (
    get_job_history_detail_service,
    get_job_history_list_service,
)
from opportunity_agent.application.contracts.job_history import (
    JobEventType,
    JobExecutionEvent,
    JobRunRecord,
    JobStatus,
)
from opportunity_agent.application.contracts.results.job_history import (
    GetJobHistoryResult,
    ListJobHistoryResult,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernancePermissionDenied,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id


def make_actor() -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer="https://identity.example.test",
        subject="project-owner",
        authenticated_at=datetime.now(UTC),
        authentication_method="unit-test",
    )


def make_records() -> tuple[JobRunRecord, tuple[JobExecutionEvent, ...]]:
    now = datetime.now(UTC)
    job_id = new_entity_id()
    run = JobRunRecord(
        job_id=job_id,
        job_type="source_discovery",
        trigger_type="scheduler",
        status=JobStatus.SUCCEEDED,
        component="dramatiq-worker",
        operation="discover",
        source_id=None,
        parent_job_id=None,
        correlation_id="corr-123",
        trace_id="a" * 32,
        attempt_count=1,
        last_event_sequence=2,
        last_error_code=None,
        last_error_category=None,
        result_summary={"discovered": 8},
        created_at=now,
        started_at=now,
        finished_at=now,
        updated_at=now,
    )
    events = (
        JobExecutionEvent(
            event_id=new_entity_id(),
            job_id=job_id,
            job_type="source_discovery",
            event_type=JobEventType.STARTED,
            occurred_at=now,
            component="dramatiq-worker",
            operation="discover",
            status=JobStatus.RUNNING,
            sequence=1,
        ),
        JobExecutionEvent(
            event_id=new_entity_id(),
            job_id=job_id,
            job_type="source_discovery",
            event_type=JobEventType.SUCCEEDED,
            occurred_at=now,
            component="dramatiq-worker",
            operation="discover",
            status=JobStatus.SUCCEEDED,
            sequence=2,
            duration_ms=1200,
            details={"discovered": 8},
        ),
    )
    return run, events


class FakeListService:
    def __init__(self, result: ListJobHistoryResult | None = None, error: Exception | None = None):
        self.result = result
        self.error = error
        self.received_query = None
        self.received_actor = None

    async def execute(self, query, *, actor):
        self.received_query = query
        self.received_actor = actor
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


class FakeDetailService:
    def __init__(self, result: GetJobHistoryResult | None = None, error: Exception | None = None):
        self.result = result
        self.error = error
        self.received_query = None
        self.received_actor = None

    async def execute(self, query, *, actor):
        self.received_query = query
        self.received_actor = actor
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


async def make_client(monkeypatch: pytest.MonkeyPatch) -> tuple[httpx.AsyncClient, object]:
    monkeypatch.setenv(
        "EVENTLINK_DATABASE_URL",
        "postgresql+psycopg://eventlink:test-only@127.0.0.1:1/eventlink",
    )
    for name in (
        "ACCESS_TOKEN_ISSUER",
        "ACCESS_TOKEN_AUDIENCE",
        "ACCESS_TOKEN_JWKS_URL",
        "SOURCE_GOVERNANCE_OWNER_ISSUER",
        "SOURCE_GOVERNANCE_OWNER_SUBJECT",
    ):
        monkeypatch.delenv(name, raising=False)
    app = create_app()
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    )
    return client, app


@pytest.mark.asyncio
async def test_job_history_list_returns_explicit_page_and_no_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, _ = make_records()
    service = FakeListService(ListJobHistoryResult((run,), 1, 10, 0))
    client, app = await make_client(monkeypatch)
    actor = make_actor()
    app.dependency_overrides[get_authenticated_actor] = lambda: actor
    app.dependency_overrides[get_job_history_list_service] = lambda: service
    try:
        response = await client.get(
            "/api/v1/admin/job-history",
            params={
                "limit": 10,
                "offset": 0,
                "status": "succeeded",
                "job_type": "source_discovery",
            },
        )
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        payload = response.json()
        assert payload["total_count"] == 1
        assert payload["items"][0]["job_id"] == str(run.job_id)
        assert payload["items"][0]["status"] == "succeeded"
        assert payload["items"][0]["result_summary"] == {"discovered": 8}
        assert service.received_query.status is JobStatus.SUCCEEDED
        assert service.received_query.job_type == "source_discovery"
        assert service.received_actor is actor
    finally:
        await client.aclose()
        await app.state.database_engine.dispose()


@pytest.mark.asyncio
async def test_job_history_detail_returns_ordered_events_and_no_store(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, events = make_records()
    service = FakeDetailService(GetJobHistoryResult(run, events, 20, 0))
    client, app = await make_client(monkeypatch)
    actor = make_actor()
    app.dependency_overrides[get_authenticated_actor] = lambda: actor
    app.dependency_overrides[get_job_history_detail_service] = lambda: service
    try:
        response = await client.get(f"/api/v1/admin/job-history/{run.job_id}")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        payload = response.json()
        assert payload["job"]["job_id"] == str(run.job_id)
        assert [event["sequence"] for event in payload["events"]] == [1, 2]
        assert [event["event_type"] for event in payload["events"]] == ["started", "succeeded"]
        assert service.received_query.job_id == run.job_id
        assert service.received_actor is actor
    finally:
        await client.aclose()
        await app.state.database_engine.dispose()


@pytest.mark.asyncio
async def test_job_history_routes_reject_missing_bearer_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, app = await make_client(monkeypatch)
    try:
        response = await client.get("/api/v1/admin/job-history")
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
    finally:
        await client.aclose()
        await app.state.database_engine.dispose()


@pytest.mark.asyncio
async def test_job_history_routes_reject_non_owner_and_hide_missing_jobs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, app = await make_client(monkeypatch)
    actor = make_actor()
    app.dependency_overrides[get_authenticated_actor] = lambda: actor
    denied_list = FakeListService(
        error=SourceGovernancePermissionDenied(
            permission=SourceGovernancePermission.VIEW_JOB_HISTORY,
            reason="ACTOR_IS_NOT_PROJECT_OWNER",
        )
    )
    app.dependency_overrides[get_job_history_list_service] = lambda: denied_list
    app.dependency_overrides[get_job_history_detail_service] = lambda: FakeDetailService(
        error=ApplicationResourceNotFound("JobRun", "not-found")
    )
    try:
        denied = await client.get("/api/v1/admin/job-history")
        missing = await client.get(f"/api/v1/admin/job-history/{new_entity_id()}")
        assert denied.status_code == 403
        assert missing.status_code == 404
        assert "not-found" not in missing.text
    finally:
        await client.aclose()
        await app.state.database_engine.dispose()
