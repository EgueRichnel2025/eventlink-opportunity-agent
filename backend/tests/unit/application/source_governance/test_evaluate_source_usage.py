"""Application tests for preflight decisions loaded from the persisted registry."""

from datetime import UTC, datetime, timedelta
from typing import Self

import pytest

from opportunity_agent.application.contracts.commands import EvaluateSourceUsageCommand
from opportunity_agent.application.use_cases.source_governance import EvaluateSourceUsage
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)

NOW = datetime.now(UTC)


def authorization_for(
    source_id: EntityId,
    *,
    operation: SourceOperation = SourceOperation.FETCH_DETAILS,
    due_at: datetime | None = NOW + timedelta(days=30),
) -> SourceAuthorizationRevision:
    authorization = SourceAuthorization(
        source_id=source_id,
        source_name="Approved test source",
        governance_status=GovernanceStatus.APPROVED,
        approved_scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.PUBLIC_FEED,
                        operation=operation,
                        content_type="text/html",
                        purpose="opportunity_discovery",
                    )
                }
            )
        ),
        policy_reference="https://example.org/terms",
        policy_version="test-v1",
        reviewed_at=NOW - timedelta(days=1),
        review_due_at=due_at,
    )
    return SourceAuthorizationRevision(
        authorization=authorization,
        version=1,
        recorded_at=NOW,
        decided_by="application-governance-test",
        change_reason="Reviewed source permissions for application testing.",
    )


def command(
    source_id: EntityId,
    *,
    operation: SourceOperation = SourceOperation.FETCH_DETAILS,
    operational_status: OperationalStatus | None = OperationalStatus.ENABLED,
    content_type: str | None = "text/html",
) -> EvaluateSourceUsageCommand:
    return EvaluateSourceUsageCommand(
        source_id=source_id,
        operational_status=operational_status,
        access_method=SourceAccessMethod.PUBLIC_FEED,
        operation=operation,
        content_type=content_type,
        purpose="opportunity_discovery",
    )


class MemoryAuthorizationRepository:
    """Small current-state registry used by application tests."""

    def __init__(self) -> None:
        self.records: dict[EntityId, SourceAuthorizationRevision] = {}

    async def get_current(self, source_id: EntityId, *, for_update: bool = False):
        return self.records.get(source_id)

    async def get_version(self, source_id: EntityId, version: int):
        current = self.records.get(source_id)
        return current if current is not None and current.version == version else None

    async def add_initial(self, revision: SourceAuthorizationRevision) -> None:
        self.records[revision.authorization.source_id] = revision

    async def add_revision(
        self,
        revision: SourceAuthorizationRevision,
        *,
        expected_previous_version: int,
    ) -> None:
        current = self.records.get(revision.authorization.source_id)
        if current is None or current.version != expected_previous_version:
            raise RuntimeError("stale authorization revision")
        self.records[revision.authorization.source_id] = revision


class MemoryGovernanceUnitOfWork:
    """Minimal transaction wrapper around the in-memory authorization repository."""

    def __init__(self) -> None:
        self.source_authorizations = MemoryAuthorizationRepository()
        self.commit_count = 0
        self.rollback_count = 0

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if exc_type is not None:
            self.rollback_count += 1

    async def commit(self) -> None:
        self.commit_count += 1


@pytest.mark.asyncio
async def test_authorized_fetch_is_allowed_using_current_registry_state() -> None:
    source_id = new_entity_id()
    unit_of_work = MemoryGovernanceUnitOfWork()
    await unit_of_work.source_authorizations.add_initial(authorization_for(source_id))

    result = await EvaluateSourceUsage(unit_of_work).execute(command(source_id))

    assert result.source_id == source_id
    assert result.decision.allowed
    assert result.decision.denial_reason is None
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_missing_registry_entry_is_denied() -> None:
    unit_of_work = MemoryGovernanceUnitOfWork()
    result = await EvaluateSourceUsage(unit_of_work).execute(command(new_entity_id()))

    assert not result.decision.allowed
    assert result.decision.denial_reason.value == "AUTHORIZATION_MISSING"


@pytest.mark.asyncio
async def test_registry_record_for_another_source_is_denied() -> None:
    requested_source = new_entity_id()
    record = authorization_for(new_entity_id())
    # Simulate a corrupted repository response: the domain policy must still fail closed.
    unit_of_work = MemoryGovernanceUnitOfWork()
    unit_of_work.source_authorizations.records[requested_source] = record

    result = await EvaluateSourceUsage(unit_of_work).execute(command(requested_source))

    assert result.decision.denial_reason.value == "AUTHORIZATION_SOURCE_MISMATCH"


@pytest.mark.asyncio
async def test_fetch_is_denied_when_connector_is_not_enabled() -> None:
    source_id = new_entity_id()
    unit_of_work = MemoryGovernanceUnitOfWork()
    await unit_of_work.source_authorizations.add_initial(authorization_for(source_id))

    result = await EvaluateSourceUsage(unit_of_work).execute(
        command(source_id, operational_status=OperationalStatus.UNAVAILABLE)
    )

    assert result.decision.denial_reason.value == "SOURCE_NOT_OPERATIONAL"


@pytest.mark.asyncio
async def test_storage_permission_does_not_depend_on_connector_availability() -> None:
    source_id = new_entity_id()
    unit_of_work = MemoryGovernanceUnitOfWork()
    await unit_of_work.source_authorizations.add_initial(
        authorization_for(source_id, operation=SourceOperation.STORE_CONTENT)
    )

    result = await EvaluateSourceUsage(unit_of_work).execute(
        command(
            source_id,
            operation=SourceOperation.STORE_CONTENT,
            operational_status=OperationalStatus.UNAVAILABLE,
        )
    )

    assert result.decision.allowed


@pytest.mark.asyncio
async def test_review_overdue_is_denied_using_actual_evaluation_time() -> None:
    source_id = new_entity_id()
    unit_of_work = MemoryGovernanceUnitOfWork()
    await unit_of_work.source_authorizations.add_initial(
        authorization_for(source_id, due_at=datetime.now(UTC) - timedelta(seconds=1))
    )

    result = await EvaluateSourceUsage(unit_of_work).execute(command(source_id))

    assert result.decision.denial_reason.value == "REVIEW_OVERDUE"


@pytest.mark.asyncio
async def test_record_source_authorization_revision_registers_initial_decision() -> None:
    from opportunity_agent.application.contracts.commands import (
        RecordSourceAuthorizationRevisionCommand,
    )
    from opportunity_agent.application.use_cases.source_governance import (
        RecordSourceAuthorizationRevision,
    )

    source_id = new_entity_id()
    revision = authorization_for(source_id)
    unit_of_work = MemoryGovernanceUnitOfWork()

    result = await RecordSourceAuthorizationRevision(unit_of_work).execute(
        RecordSourceAuthorizationRevisionCommand(revision=revision)
    )

    assert result.revision == revision
    assert unit_of_work.source_authorizations.records[source_id] == revision
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_record_source_authorization_revision_appends_optimistic_transition() -> None:
    from opportunity_agent.application.contracts.commands import (
        RecordSourceAuthorizationRevisionCommand,
    )
    from opportunity_agent.application.use_cases.source_governance import (
        RecordSourceAuthorizationRevision,
    )

    source_id = new_entity_id()
    initial = authorization_for(source_id)
    suspended = SourceAuthorizationRevision(
        authorization=initial.authorization.suspend(),
        version=2,
        recorded_at=datetime.now(UTC),
        decided_by="governance-reviewer",
        change_reason="Suspended after a policy change.",
    )
    unit_of_work = MemoryGovernanceUnitOfWork()
    unit_of_work.source_authorizations.records[source_id] = initial

    result = await RecordSourceAuthorizationRevision(unit_of_work).execute(
        RecordSourceAuthorizationRevisionCommand(
            revision=suspended,
            expected_previous_version=1,
        )
    )

    assert result.revision == suspended
    assert unit_of_work.source_authorizations.records[source_id] == suspended
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_record_source_authorization_revision_does_not_commit_stale_decision() -> None:
    from opportunity_agent.application.contracts.commands import (
        RecordSourceAuthorizationRevisionCommand,
    )
    from opportunity_agent.application.use_cases.source_governance import (
        RecordSourceAuthorizationRevision,
    )

    source_id = new_entity_id()
    current = authorization_for(source_id)
    stale = SourceAuthorizationRevision(
        authorization=current.authorization.suspend(),
        version=2,
        recorded_at=datetime.now(UTC),
        decided_by="governance-reviewer",
        change_reason="Stale decision attempt.",
    )
    unit_of_work = MemoryGovernanceUnitOfWork()
    unit_of_work.source_authorizations.records[source_id] = current

    with pytest.raises(RuntimeError, match="stale authorization revision"):
        await RecordSourceAuthorizationRevision(unit_of_work).execute(
            RecordSourceAuthorizationRevisionCommand(
                revision=stale,
                expected_previous_version=0,
            )
        )

    assert unit_of_work.source_authorizations.records[source_id] == current
    assert unit_of_work.commit_count == 0
    assert unit_of_work.rollback_count == 1
