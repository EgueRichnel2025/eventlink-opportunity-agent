"""Tests for the authenticated source governance administration workflow."""

from datetime import UTC, datetime, timedelta
from typing import Self

import pytest

from opportunity_agent.application.contracts.commands.manage_source_governance import (
    ApproveSourceCommand,
    RegisterSourceCommand,
    RejectSourceCommand,
    RequestSourceReviewCommand,
    SuspendSourceCommand,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernancePermissionDenied,
    SourceGovernanceTransitionDenied,
)
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.source_governance import ManageSourceGovernance
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.authoritative_field_grant import (
    AuthoritativeFieldGrant,
    FieldAuthorityBasis,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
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


def approved_scope() -> ApprovedScope:
    return ApprovedScope(
        uses=frozenset(
            {
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_FEED,
                    operation=SourceOperation.DISCOVER,
                    content_type="application/rss+xml",
                    purpose="opportunity_discovery",
                ),
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_FEED,
                    operation=SourceOperation.STORE_CONTENT,
                    content_type="text/html",
                    purpose="opportunity_discovery",
                ),
            }
        )
    )


class MemoryAuthorizationRepository:
    """Version-aware current-state registry used by administration tests."""

    def __init__(self) -> None:
        self.records: dict[EntityId, SourceAuthorizationRevision] = {}

    async def get_current(self, source_id: EntityId, *, for_update: bool = False):
        return self.records.get(source_id)

    async def get_version(self, source_id: EntityId, version: int):
        current = self.records.get(source_id)
        return current if current is not None and current.version == version else None

    async def add_initial(self, revision: SourceAuthorizationRevision) -> None:
        if revision.authorization.source_id in self.records:
            raise RuntimeError("duplicate source")
        self.records[revision.authorization.source_id] = revision

    async def add_revision(
        self,
        revision: SourceAuthorizationRevision,
        *,
        expected_previous_version: int,
    ) -> None:
        current = self.records.get(revision.authorization.source_id)
        if current is None or current.version != expected_previous_version:
            raise RuntimeError("stale source authorization revision")
        self.records[revision.authorization.source_id] = revision


class MemoryGovernanceUnitOfWork:
    """Small transaction adapter around the in-memory source authorization registry."""

    def __init__(self) -> None:
        self.source_authorizations = MemoryAuthorizationRepository()
        self.enter_count = 0
        self.commit_count = 0
        self.rollback_count = 0

    async def __aenter__(self) -> Self:
        self.enter_count += 1
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if exc_type is not None:
            self.rollback_count += 1

    async def commit(self) -> None:
        self.commit_count += 1


class NeverOpenUnitOfWork:
    """Detect unauthorized source-existence probes before any repository access."""

    async def __aenter__(self):
        raise AssertionError("unauthorized actor reached the registry")

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


@pytest.mark.asyncio
async def test_owner_can_register_approve_suspend_request_review_and_reject() -> None:
    actor = owner_actor()
    unit_of_work = MemoryGovernanceUnitOfWork()
    service = ManageSourceGovernance(unit_of_work, owner_authorizer())

    registered = await service.register_source(
        RegisterSourceCommand(
            source_name="Official scholarship source",
            actor=actor,
            change_reason="Registered for terms and permission review.",
        )
    )
    source_id = registered.revision.authorization.source_id
    with pytest.raises(SourceGovernanceTransitionDenied):
        await service.request_review(
            RequestSourceReviewCommand(
                source_id=source_id,
                actor=actor,
                change_reason="Duplicate review request while already pending.",
            )
        )
    assert registered.revision.version == 1
    assert registered.revision.authorization.governance_status is GovernanceStatus.REVIEW_REQUIRED
    assert registered.revision.decided_by == actor.audit_reference
    assert registered.revision.authorization.approved_scope is None

    approved = await service.approve_source(
        ApproveSourceCommand(
            source_id=source_id,
            actor=actor,
            approved_scope=approved_scope(),
            authoritative_fields=frozenset(
                {
                    AuthoritativeFieldGrant(
                        category="fellowship",
                        field_path="opportunity.title",
                        basis=FieldAuthorityBasis.OFFICIAL_ORGANIZER_OR_PROGRAM,
                        basis_reference="https://official.example/organizer",
                    )
                }
            ),
            policy_reference="https://official.example/terms",
            policy_version="2026-12",
            review_due_at=NOW + timedelta(days=365),
            change_reason="The official terms and exact access scope were reviewed.",
        )
    )
    assert approved.revision.version == 2
    assert approved.revision.authorization.governance_status is GovernanceStatus.APPROVED
    assert approved.revision.authorization.approved_scope == approved_scope()
    assert approved.revision.authorization.authoritative_fields == frozenset(
        {
            AuthoritativeFieldGrant(
                category="fellowship",
                field_path="opportunity.title",
                basis=FieldAuthorityBasis.OFFICIAL_ORGANIZER_OR_PROGRAM,
                basis_reference="https://official.example/organizer",
            )
        }
    )

    suspended = await service.suspend_source(
        SuspendSourceCommand(
            source_id=source_id,
            actor=actor,
            change_reason="Suspended while a policy update is investigated.",
        )
    )
    assert suspended.revision.version == 3
    assert suspended.revision.authorization.governance_status is GovernanceStatus.SUSPENDED
    assert suspended.revision.authorization.approved_scope == approved_scope()
    with pytest.raises(SourceGovernanceTransitionDenied):
        await service.suspend_source(
            SuspendSourceCommand(
                source_id=source_id,
                actor=actor,
                change_reason="Duplicate suspension request.",
            )
        )

    review = await service.request_review(
        RequestSourceReviewCommand(
            source_id=source_id,
            actor=actor,
            change_reason="A new policy review is required before further use.",
        )
    )
    assert review.revision.version == 4
    assert review.revision.authorization.governance_status is GovernanceStatus.REVIEW_REQUIRED

    rejected = await service.reject_source(
        RejectSourceCommand(
            source_id=source_id,
            actor=actor,
            change_reason="The new terms prohibit the required processing.",
        )
    )
    assert rejected.revision.version == 5
    assert rejected.revision.authorization.governance_status is GovernanceStatus.REJECTED
    assert rejected.revision.decided_by == actor.audit_reference
    with pytest.raises(SourceGovernanceTransitionDenied):
        await service.reject_source(
            RejectSourceCommand(
                source_id=source_id,
                actor=actor,
                change_reason="Duplicate rejection request.",
            )
        )
    assert len(unit_of_work.source_authorizations.records) == 1


@pytest.mark.asyncio
async def test_non_owner_is_rejected_before_any_registry_read() -> None:
    non_owner = AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject="ordinary-user-02",
        authenticated_at=NOW,
        authentication_method="test-bearer",
    )
    service = ManageSourceGovernance(NeverOpenUnitOfWork(), owner_authorizer())  # type: ignore[arg-type]

    with pytest.raises(SourceGovernancePermissionDenied) as error:
        await service.approve_source(
            ApproveSourceCommand(
                source_id=new_entity_id(),
                actor=non_owner,
                approved_scope=approved_scope(),
                policy_reference="https://official.example/terms",
                policy_version="2026-12",
                change_reason="Unauthorized approval attempt.",
            )
        )

    assert error.value.reason == "ACTOR_IS_NOT_PROJECT_OWNER"


@pytest.mark.asyncio
async def test_approval_of_unknown_source_returns_not_found() -> None:
    from opportunity_agent.domain.shared.identifiers import new_entity_id

    service = ManageSourceGovernance(MemoryGovernanceUnitOfWork(), owner_authorizer())

    with pytest.raises(ApplicationResourceNotFound):
        await service.approve_source(
            ApproveSourceCommand(
                source_id=new_entity_id(),
                actor=owner_actor(),
                approved_scope=approved_scope(),
                policy_reference="https://official.example/terms",
                policy_version="2026-12",
                change_reason="Approval attempt for unknown source.",
            )
        )


@pytest.mark.asyncio
async def test_rejected_source_cannot_be_approved_again() -> None:
    actor = owner_actor()
    unit_of_work = MemoryGovernanceUnitOfWork()
    service = ManageSourceGovernance(unit_of_work, owner_authorizer())
    registered = await service.register_source(
        RegisterSourceCommand(
            source_name="Source to reject",
            actor=actor,
            change_reason="Registered for review.",
        )
    )
    source_id = registered.revision.authorization.source_id
    rejected = await service.reject_source(
        RejectSourceCommand(
            source_id=source_id,
            actor=actor,
            change_reason="Incompatible terms.",
        )
    )

    with pytest.raises(SourceGovernanceTransitionDenied):
        await service.approve_source(
            ApproveSourceCommand(
                source_id=source_id,
                actor=actor,
                approved_scope=approved_scope(),
                policy_reference="https://official.example/terms",
                policy_version="2026-12",
                change_reason="Attempt to reopen rejected source.",
            )
        )

    assert unit_of_work.source_authorizations.records[source_id] == rejected.revision
