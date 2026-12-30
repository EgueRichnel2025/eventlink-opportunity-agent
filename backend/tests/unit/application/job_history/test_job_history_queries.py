"""Tests for owner-authorized Job History read use cases."""

from datetime import UTC, datetime
from typing import Self

import pytest

from opportunity_agent.application.contracts.job_history import (
    JobEventType,
    JobExecutionEvent,
    JobRunRecord,
    JobStatus,
)
from opportunity_agent.application.contracts.queries.get_job_history import GetJobHistoryQuery
from opportunity_agent.application.contracts.queries.list_job_history import ListJobHistoryQuery
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import SourceGovernancePermissionDenied
from opportunity_agent.application.use_cases.job_history import GetJobHistory, ListJobHistory
from opportunity_agent.domain.shared.identifiers import new_entity_id


class FakeAuthorizer:
    def __init__(self, *, deny: bool = False) -> None:
        self.deny = deny
        self.permissions: list[SourceGovernancePermission] = []

    def require_permission(
        self,
        actor: AuthenticatedActor,
        permission: SourceGovernancePermission,
    ) -> None:
        self.permissions.append(permission)
        if self.deny:
            raise SourceGovernancePermissionDenied(
                permission=permission,
                reason="ACTOR_IS_NOT_PROJECT_OWNER",
            )


class FakeJobHistoryRepository:
    def __init__(self, job: JobRunRecord, events: tuple[JobExecutionEvent, ...]) -> None:
        self.job = job
        self.events = events
        self.list_runs_calls: list[dict[str, object]] = []
        self.list_events_calls: list[dict[str, object]] = []

    async def list_runs(self, **kwargs):
        self.list_runs_calls.append(kwargs)
        return (self.job,), 1

    async def get_run(self, job_id):
        return self.job if job_id == self.job.job_id else None

    async def list_events(self, job_id, **kwargs):
        self.list_events_calls.append({"job_id": job_id, **kwargs})
        return tuple(event for event in self.events if event.job_id == job_id)

    async def append(self, event):
        raise AssertionError("Read-only job-history use cases must not append events.")


class FakeUnitOfWork:
    def __init__(self, repository: FakeJobHistoryRepository) -> None:
        self.job_history = repository
        self.entered = False

    async def __aenter__(self) -> Self:
        self.entered = True
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


class NeverOpenUnitOfWork:
    async def __aenter__(self):
        raise AssertionError("Unauthorized actor reached the job history repository.")

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


def actor() -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer="https://identity.example.test",
        subject="project-owner",
        authenticated_at=datetime.now(UTC),
        authentication_method="unit-test",
    )


def records() -> tuple[JobRunRecord, tuple[JobExecutionEvent, ...]]:
    now = datetime.now(UTC)
    job_id = new_entity_id()
    job = JobRunRecord(
        job_id=job_id,
        job_type="source_discovery",
        trigger_type="scheduler",
        status=JobStatus.SUCCEEDED,
        component="dramatiq-worker",
        operation="discover",
        source_id=None,
        parent_job_id=None,
        correlation_id="correlation-unit-test",
        trace_id="a" * 32,
        attempt_count=1,
        last_event_sequence=2,
        last_error_code=None,
        last_error_category=None,
        result_summary={"discovered": 4},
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
            details={"discovered": 4},
        ),
    )
    return job, events


@pytest.mark.asyncio
async def test_list_job_history_requires_owner_and_returns_bounded_page() -> None:
    job, events = records()
    repository = FakeJobHistoryRepository(job, events)
    unit_of_work = FakeUnitOfWork(repository)
    authorizer = FakeAuthorizer()
    service = ListJobHistory(lambda: unit_of_work, authorizer)

    result = await service.execute(
        ListJobHistoryQuery(
            limit=20, offset=10, status=JobStatus.SUCCEEDED, job_type=" source_discovery "
        ),
        actor=actor(),
    )

    assert authorizer.permissions == [SourceGovernancePermission.VIEW_JOB_HISTORY]
    assert unit_of_work.entered is True
    assert result.jobs == (job,)
    assert result.total_count == 1
    assert repository.list_runs_calls == [
        {"limit": 20, "offset": 10, "status": JobStatus.SUCCEEDED, "job_type": "source_discovery"}
    ]


@pytest.mark.asyncio
async def test_list_job_history_rejects_non_owner_before_opening_database() -> None:
    authorizer = FakeAuthorizer(deny=True)
    service = ListJobHistory(lambda: NeverOpenUnitOfWork(), authorizer)  # type: ignore[arg-type]

    with pytest.raises(SourceGovernancePermissionDenied):
        await service.execute(ListJobHistoryQuery(), actor=actor())

    assert authorizer.permissions == [SourceGovernancePermission.VIEW_JOB_HISTORY]


@pytest.mark.asyncio
async def test_get_job_history_returns_only_the_requested_jobs_ordered_events() -> None:
    job, events = records()
    repository = FakeJobHistoryRepository(job, events)
    unit_of_work = FakeUnitOfWork(repository)
    authorizer = FakeAuthorizer()
    service = GetJobHistory(lambda: unit_of_work, authorizer)

    result = await service.execute(
        GetJobHistoryQuery(job_id=job.job_id, event_limit=10, event_offset=1),
        actor=actor(),
    )

    assert result.job == job
    assert result.events == events
    assert repository.list_events_calls == [{"job_id": job.job_id, "limit": 10, "offset": 1}]
    assert authorizer.permissions == [SourceGovernancePermission.VIEW_JOB_HISTORY]


@pytest.mark.asyncio
async def test_get_job_history_returns_not_found_without_exposing_other_jobs() -> None:
    job, events = records()
    repository = FakeJobHistoryRepository(job, events)
    service = GetJobHistory(lambda: FakeUnitOfWork(repository), FakeAuthorizer())

    from opportunity_agent.application.errors import ApplicationResourceNotFound

    with pytest.raises(ApplicationResourceNotFound):
        await service.execute(GetJobHistoryQuery(job_id=new_entity_id()), actor=actor())
