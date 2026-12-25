"""Tests for owner-authorized source governance registry reads."""

from datetime import UTC, datetime
from typing import Self

import pytest

from opportunity_agent.application.contracts.queries.list_source_governance import (
    ListSourceGovernanceQuery,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import SourceGovernancePermissionDenied
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.source_governance import ListSourceGovernance
from opportunity_agent.domain.shared.identifiers import new_entity_id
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
    SourceAccessMethod,
    SourceOperation,
)

OWNER_ISSUER = "https://identity.example.test"
OWNER_SUBJECT = "project-owner"


def actor(subject: str = OWNER_SUBJECT) -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject=subject,
        authenticated_at=datetime.now(UTC),
        authentication_method="unit-test",
    )


class MemoryAuthorizationRepository:
    def __init__(self, revisions: tuple[SourceAuthorizationRevision, ...]) -> None:
        self.revisions = revisions
        self.calls: list[tuple[GovernanceStatus | None, int, int]] = []

    async def list_current_page(self, *, status, limit, offset):
        self.calls.append((status, limit, offset))
        matching = tuple(
            revision
            for revision in self.revisions
            if status is None or revision.authorization.governance_status is status
        )
        return matching[offset : offset + limit], len(matching)


class MemoryUnitOfWork:
    def __init__(self, revisions: tuple[SourceAuthorizationRevision, ...]) -> None:
        self.source_authorizations = MemoryAuthorizationRepository(revisions)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


class NeverOpenUnitOfWork:
    async def __aenter__(self):
        raise AssertionError("unauthorized actor reached the registry")

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


def revision(status: GovernanceStatus, name: str) -> SourceAuthorizationRevision:
    if status is GovernanceStatus.APPROVED:
        authorization = SourceAuthorization.register(name).approve(
            scope=ApprovedScope(
                uses=frozenset(
                    {
                        ApprovedUse(
                            access_method=SourceAccessMethod.OFFICIAL_API,
                            operation=SourceOperation.DISCOVER,
                            content_type="application/json",
                            purpose="opportunity_discovery",
                        )
                    }
                )
            ),
            policy_reference="https://source.example/terms",
            policy_version="2026-12",
            reviewed_at=datetime.now(UTC),
        )
    else:
        authorization = SourceAuthorization.register(name)
        if status is GovernanceStatus.SUSPENDED:
            authorization = authorization.suspend()
        elif status is GovernanceStatus.REJECTED:
            authorization = authorization.reject()
    return SourceAuthorizationRevision(
        authorization=authorization,
        version=1,
        recorded_at=datetime.now(UTC),
        decided_by="owner",
        change_reason="Registered for review.",
    )


def authorizer() -> ProjectOwnerSourceGovernanceAuthorizer:
    return ProjectOwnerSourceGovernanceAuthorizer(
        owner_issuer=OWNER_ISSUER,
        owner_subject=OWNER_SUBJECT,
    )


@pytest.mark.asyncio
async def test_owner_can_list_current_sources_with_status_filter_and_pagination() -> None:
    sources = (
        revision(GovernanceStatus.REVIEW_REQUIRED, "Feed awaiting review"),
        revision(GovernanceStatus.APPROVED, "Approved public API"),
        revision(GovernanceStatus.REJECTED, "Rejected source"),
    )
    unit_of_work = MemoryUnitOfWork(sources)
    service = ListSourceGovernance(unit_of_work, authorizer())

    result = await service.execute(
        ListSourceGovernanceQuery(
            limit=1,
            offset=0,
            status=GovernanceStatus.REVIEW_REQUIRED,
        ),
        actor=actor(),
    )

    assert result.sources == (sources[0],)
    assert result.total_count == 1
    assert result.limit == 1
    assert result.offset == 0
    assert unit_of_work.source_authorizations.calls == [
        (GovernanceStatus.REVIEW_REQUIRED, 1, 0)
    ]


@pytest.mark.asyncio
async def test_owner_can_list_all_sources_without_status_filter() -> None:
    sources = (
        revision(GovernanceStatus.REVIEW_REQUIRED, "Feed awaiting review"),
        revision(GovernanceStatus.APPROVED, "Approved public API"),
    )
    service = ListSourceGovernance(MemoryUnitOfWork(sources), authorizer())

    result = await service.execute(ListSourceGovernanceQuery(), actor=actor())

    assert len(result.sources) == 2
    assert result.total_count == 2


@pytest.mark.asyncio
async def test_non_owner_is_rejected_before_registry_is_opened() -> None:
    service = ListSourceGovernance(NeverOpenUnitOfWork(), authorizer())  # type: ignore[arg-type]

    with pytest.raises(SourceGovernancePermissionDenied) as error:
        await service.execute(ListSourceGovernanceQuery(), actor=actor("other-user"))

    assert error.value.reason == "ACTOR_IS_NOT_PROJECT_OWNER"
