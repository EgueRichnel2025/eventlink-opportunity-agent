"""Tests for owner-authorized reads of immutable source governance decisions."""

from datetime import UTC, datetime
from typing import Self

import pytest

from opportunity_agent.application.contracts.queries.list_source_governance_history import (
    ListSourceGovernanceHistoryQuery,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernancePermissionDenied,
)
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.source_governance import (
    ListSourceGovernanceHistory,
)
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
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


def revision(
    source_id: EntityId,
    version: int,
    status: GovernanceStatus,
) -> SourceAuthorizationRevision:
    authorization = SourceAuthorization.register("Reviewed opportunity feed")
    authorization = SourceAuthorization(
        source_id=source_id,
        source_name=authorization.source_name,
        governance_status=status,
    )
    return SourceAuthorizationRevision(
        authorization=authorization,
        version=version,
        recorded_at=datetime(2026, 12, 20 + version, tzinfo=UTC),
        decided_by=f"owner:revision-{version}",
        change_reason=f"Governance decision {version}.",
    )


class MemoryAuthorizationRepository:
    def __init__(self, histories: dict[EntityId, tuple[SourceAuthorizationRevision, ...]]) -> None:
        self.histories = histories
        self.list_calls: list[tuple[EntityId, int, int]] = []

    async def get_current(self, source_id: EntityId, *, for_update: bool = False):
        history = self.histories.get(source_id, ())
        return max(history, key=lambda item: item.version) if history else None

    async def list_versions(self, source_id: EntityId, *, limit: int, offset: int):
        self.list_calls.append((source_id, limit, offset))
        history = tuple(
            sorted(
                self.histories.get(source_id, ()),
                key=lambda item: item.version,
                reverse=True,
            )
        )
        return history[offset : offset + limit], len(history)


class MemoryUnitOfWork:
    def __init__(self, histories: dict[EntityId, tuple[SourceAuthorizationRevision, ...]]) -> None:
        self.source_authorizations = MemoryAuthorizationRepository(histories)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


class NeverOpenUnitOfWork:
    async def __aenter__(self):
        raise AssertionError("unauthorized actor reached the source history")

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


def authorizer() -> ProjectOwnerSourceGovernanceAuthorizer:
    return ProjectOwnerSourceGovernanceAuthorizer(
        owner_issuer=OWNER_ISSUER,
        owner_subject=OWNER_SUBJECT,
    )


@pytest.mark.asyncio
async def test_owner_can_list_immutable_history_newest_first() -> None:
    source_id = new_entity_id()
    history = (
        revision(source_id, 1, GovernanceStatus.REVIEW_REQUIRED),
        revision(source_id, 2, GovernanceStatus.SUSPENDED),
        revision(source_id, 3, GovernanceStatus.REVIEW_REQUIRED),
    )
    unit_of_work = MemoryUnitOfWork({source_id: history})
    service = ListSourceGovernanceHistory(unit_of_work, authorizer())

    result = await service.execute(
        ListSourceGovernanceHistoryQuery(source_id=source_id, limit=2, offset=0),
        actor=actor(),
    )

    assert result.source_id == source_id
    assert tuple(item.version for item in result.revisions) == (3, 2)
    assert tuple(item.decided_by for item in result.revisions) == (
        "owner:revision-3",
        "owner:revision-2",
    )
    assert result.total_count == 3
    assert result.limit == 2
    assert result.offset == 0
    assert unit_of_work.source_authorizations.list_calls == [(source_id, 2, 0)]


@pytest.mark.asyncio
async def test_history_for_unknown_source_returns_not_found() -> None:
    service = ListSourceGovernanceHistory(MemoryUnitOfWork({}), authorizer())

    with pytest.raises(ApplicationResourceNotFound):
        await service.execute(
            ListSourceGovernanceHistoryQuery(source_id=new_entity_id()),
            actor=actor(),
        )


@pytest.mark.asyncio
async def test_non_owner_is_rejected_before_history_repository_access() -> None:
    service = ListSourceGovernanceHistory(
        NeverOpenUnitOfWork(),  # type: ignore[arg-type]
        authorizer(),
    )

    with pytest.raises(SourceGovernancePermissionDenied) as error:
        await service.execute(
            ListSourceGovernanceHistoryQuery(source_id=new_entity_id()),
            actor=actor("other-user"),
        )

    assert error.value.reason == "ACTOR_IS_NOT_PROJECT_OWNER"
