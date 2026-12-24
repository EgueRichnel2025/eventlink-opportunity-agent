"""Application tests for preflight decisions loaded from the persisted registry."""

from datetime import UTC, datetime, timedelta
from typing import Self

import pytest

from opportunity_agent.application.contracts.commands import (
    EvaluateSourceUsageCommand,
    RecordSourceAuthorizationRevisionCommand,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.source_governance import (
    EvaluateSourceUsage,
    RecordSourceAuthorizationRevision,
)
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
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

OWNER_ISSUER = "https://identity.example.test"
OWNER_SUBJECT = "project-owner-01"


def owner_actor() -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject=OWNER_SUBJECT,
        authenticated_at=NOW,
        authentication_method="test-bearer",
    )


def owner_authorizer() -> ProjectOwnerSourceGovernanceAuthorizer:
    return ProjectOwnerSourceGovernanceAuthorizer(
        owner_issuer=OWNER_ISSUER,
        owner_subject=OWNER_SUBJECT,
    )


def authorization_for(
    source_id: EntityId,
    *,
    operation: SourceOperation = SourceOperation.FETCH_DETAILS,
    due_at: datetime | None = NOW + timedelta(days=30),
    access_method: SourceAccessMethod = SourceAccessMethod.PUBLIC_FEED,
    purpose: str = "opportunity_discovery",
    approved_hosts: frozenset[str] = frozenset(),
) -> SourceAuthorizationRevision:
    authorization = SourceAuthorization(
        source_id=source_id,
        source_name="Approved test source",
        governance_status=GovernanceStatus.APPROVED,
        approved_scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=access_method,
                        operation=operation,
                        content_type="text/html",
                        purpose=purpose,
                    )
                }
            )
        ),
        approved_hosts=approved_hosts,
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
    content_type: str | None = "text/html",
    destination_host: str | None = None,
    access_method: SourceAccessMethod = SourceAccessMethod.PUBLIC_FEED,
    purpose: str = "opportunity_discovery",
) -> EvaluateSourceUsageCommand:
    return EvaluateSourceUsageCommand(
        source_id=source_id,
        access_method=access_method,
        operation=operation,
        content_type=content_type,
        purpose=purpose,
        destination_host=destination_host,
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


class MemoryOperationalStateRepository:
    """Persisted current operational states for application tests."""

    def __init__(self) -> None:
        self.records: dict[EntityId, SourceOperationalState] = {}

    async def get_current(self, source_id: EntityId) -> SourceOperationalState | None:
        return self.records.get(source_id)

    async def add_initial(self, state: SourceOperationalState) -> None:
        self.records[state.source_id] = state

    async def update(
        self, state: SourceOperationalState, *, expected_previous_version: int
    ) -> None:
        current = self.records[state.source_id]
        if current.version != expected_previous_version:
            raise RuntimeError("stale operational state")
        self.records[state.source_id] = state


def operational_state(
    source_id: EntityId,
    status: OperationalStatus = OperationalStatus.ENABLED,
) -> SourceOperationalState:
    return SourceOperationalState(
        source_id=source_id,
        status=status,
        version=1,
        observed_at=NOW,
        observed_by="test-health-monitor",
        change_reason="Test connector health observation.",
    )


class MemoryGovernanceUnitOfWork:
    """Minimal transaction wrapper around the in-memory authorization repository."""

    def __init__(self) -> None:
        self.source_authorizations = MemoryAuthorizationRepository()
        self.source_operational_states = MemoryOperationalStateRepository()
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
    unit_of_work.source_operational_states.records[source_id] = operational_state(source_id)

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
    unit_of_work.source_operational_states.records[source_id] = operational_state(
        source_id, OperationalStatus.UNAVAILABLE
    )

    result = await EvaluateSourceUsage(unit_of_work).execute(command(source_id))

    assert result.decision.denial_reason.value == "SOURCE_NOT_OPERATIONAL"


@pytest.mark.asyncio
async def test_fetch_is_denied_when_no_operational_observation_exists() -> None:
    source_id = new_entity_id()
    unit_of_work = MemoryGovernanceUnitOfWork()
    await unit_of_work.source_authorizations.add_initial(authorization_for(source_id))

    result = await EvaluateSourceUsage(unit_of_work).execute(command(source_id))

    assert result.decision.denial_reason.value == "SOURCE_NOT_OPERATIONAL"


@pytest.mark.asyncio
async def test_storage_permission_does_not_depend_on_connector_availability() -> None:
    source_id = new_entity_id()
    unit_of_work = MemoryGovernanceUnitOfWork()
    await unit_of_work.source_authorizations.add_initial(
        authorization_for(source_id, operation=SourceOperation.STORE_CONTENT)
    )
    unit_of_work.source_operational_states.records[source_id] = operational_state(
        source_id, OperationalStatus.UNAVAILABLE
    )

    result = await EvaluateSourceUsage(unit_of_work).execute(
        command(source_id, operation=SourceOperation.STORE_CONTENT)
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
async def test_owner_can_register_a_source_pending_review() -> None:
    actor = owner_actor()
    authorization = SourceAuthorization.register("Official project source")
    source_id = authorization.source_id
    revision = SourceAuthorizationRevision(
        authorization=authorization,
        version=1,
        recorded_at=NOW,
        decided_by=actor.audit_reference,
        change_reason="Registered for documented governance review.",
    )
    unit_of_work = MemoryGovernanceUnitOfWork()

    result = await RecordSourceAuthorizationRevision(
        unit_of_work,
        owner_authorizer(),
    ).execute(RecordSourceAuthorizationRevisionCommand(revision=revision, actor=actor))

    assert result.revision == revision
    assert unit_of_work.source_authorizations.records[source_id] == revision
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_record_source_authorization_revision_appends_owner_suspension() -> None:
    source_id = new_entity_id()
    actor = owner_actor()
    current = authorization_for(source_id)
    suspended = SourceAuthorizationRevision(
        authorization=current.authorization.suspend(),
        version=2,
        recorded_at=NOW + timedelta(minutes=1),
        decided_by=actor.audit_reference,
        change_reason="Suspended after a source policy change.",
    )
    unit_of_work = MemoryGovernanceUnitOfWork()
    unit_of_work.source_authorizations.records[source_id] = current

    result = await RecordSourceAuthorizationRevision(
        unit_of_work,
        owner_authorizer(),
    ).execute(
        RecordSourceAuthorizationRevisionCommand(
            revision=suspended,
            actor=actor,
            expected_previous_version=1,
        )
    )

    assert result.revision == suspended
    assert unit_of_work.source_authorizations.records[source_id] == suspended
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_record_source_authorization_revision_does_not_commit_stale_decision() -> None:
    source_id = new_entity_id()
    actor = owner_actor()
    current = authorization_for(source_id)
    stale = SourceAuthorizationRevision(
        authorization=current.authorization.suspend(),
        version=2,
        recorded_at=NOW + timedelta(minutes=1),
        decided_by=actor.audit_reference,
        change_reason="Stale suspension attempt.",
    )
    unit_of_work = MemoryGovernanceUnitOfWork()
    unit_of_work.source_authorizations.records[source_id] = current

    with pytest.raises(RuntimeError, match="stale authorization revision"):
        await RecordSourceAuthorizationRevision(
            unit_of_work,
            owner_authorizer(),
        ).execute(
            RecordSourceAuthorizationRevisionCommand(
                revision=stale,
                actor=actor,
                expected_previous_version=0,
            )
        )

    assert unit_of_work.source_authorizations.records[source_id] == current
    assert unit_of_work.commit_count == 0
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_non_owner_cannot_register_source_or_open_registry_transaction() -> None:
    from opportunity_agent.application.errors import SourceGovernancePermissionDenied

    actor = AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject="ordinary-service-user",
        authenticated_at=NOW,
        authentication_method="test-bearer",
    )
    authorization = SourceAuthorization.register("Unapproved source")
    revision = SourceAuthorizationRevision(
        authorization=authorization,
        version=1,
        recorded_at=NOW,
        decided_by=actor.audit_reference,
        change_reason="Registration attempt.",
    )
    unit_of_work = MemoryGovernanceUnitOfWork()

    with pytest.raises(SourceGovernancePermissionDenied):
        await RecordSourceAuthorizationRevision(
            unit_of_work,
            owner_authorizer(),
        ).execute(RecordSourceAuthorizationRevisionCommand(revision=revision, actor=actor))

    assert unit_of_work.commit_count == 0
    assert unit_of_work.rollback_count == 0
    assert not unit_of_work.source_authorizations.records


@pytest.mark.asyncio
async def test_audit_actor_cannot_be_spoofed_by_governance_command() -> None:
    from opportunity_agent.application.errors import SourceGovernanceActorMismatch

    actor = owner_actor()
    authorization = SourceAuthorization.register("Audit integrity source")
    revision = SourceAuthorizationRevision(
        authorization=authorization,
        version=1,
        recorded_at=NOW,
        decided_by="someone-else|subject-9",
        change_reason="Spoofed audit actor attempt.",
    )
    unit_of_work = MemoryGovernanceUnitOfWork()

    with pytest.raises(SourceGovernanceActorMismatch):
        await RecordSourceAuthorizationRevision(
            unit_of_work,
            owner_authorizer(),
        ).execute(RecordSourceAuthorizationRevisionCommand(revision=revision, actor=actor))

    assert unit_of_work.commit_count == 0
    assert not unit_of_work.source_authorizations.records


@pytest.mark.asyncio
async def test_new_source_cannot_be_registered_as_already_approved() -> None:
    from opportunity_agent.application.errors import SourceGovernanceTransitionDenied

    actor = owner_actor()
    already_approved = authorization_for(new_entity_id())
    revision = SourceAuthorizationRevision(
        authorization=already_approved.authorization,
        version=1,
        recorded_at=NOW,
        decided_by=actor.audit_reference,
        change_reason="Approval without an initial review registration.",
    )
    unit_of_work = MemoryGovernanceUnitOfWork()

    with pytest.raises(SourceGovernanceTransitionDenied):
        await RecordSourceAuthorizationRevision(
            unit_of_work,
            owner_authorizer(),
        ).execute(RecordSourceAuthorizationRevisionCommand(revision=revision, actor=actor))

    assert unit_of_work.commit_count == 0
    assert not unit_of_work.source_authorizations.records


@pytest.mark.asyncio
async def test_evaluate_source_usage_enforces_the_approved_destination_host() -> None:
    source_id = new_entity_id()
    unit_of_work = MemoryGovernanceUnitOfWork()
    await unit_of_work.source_authorizations.add_initial(
        authorization_for(
            source_id,
            access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
            purpose="opportunity_verification",
            approved_hosts=frozenset({"provider.example"}),
        )
    )
    unit_of_work.source_operational_states.records[source_id] = operational_state(source_id)

    allowed = await EvaluateSourceUsage(unit_of_work).execute(
        command(
            source_id,
            access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
            purpose="opportunity_verification",
            destination_host="provider.example",
        )
    )
    denied = await EvaluateSourceUsage(unit_of_work).execute(
        command(
            source_id,
            access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
            purpose="opportunity_verification",
            destination_host="evil.example",
        )
    )

    assert allowed.decision.allowed
    assert denied.decision.denial_reason.value == "DESTINATION_HOST_NOT_APPROVED"
