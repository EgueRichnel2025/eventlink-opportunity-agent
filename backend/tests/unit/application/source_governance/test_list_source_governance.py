"""Tests for owner-authorized source governance registry reads."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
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
        self.operational_states: dict[object, SourceOperationalState] = {}
        self.calls: list[
            tuple[
                GovernanceStatus | None,
                int,
                int,
                str | None,
                datetime | None,
                OperationalStatus | None,
                datetime | None,
            ]
        ] = []

    async def list_current_page(
        self,
        *,
        status,
        limit,
        offset,
        search=None,
        review_due_before=None,
        operational_status=None,
        operational_observed_before=None,
    ):
        self.calls.append(
            (
                status,
                limit,
                offset,
                search,
                review_due_before,
                operational_status,
                operational_observed_before,
            )
        )
        matching = tuple(
            revision
            for revision in self.revisions
            if (
                (status is None or revision.authorization.governance_status is status)
                and (
                    search is None
                    or search.casefold() in revision.authorization.source_name.casefold()
                )
                and (
                    review_due_before is None
                    or (
                        revision.authorization.review_due_at is not None
                        and revision.authorization.review_due_at <= review_due_before
                    )
                )
                and (
                    operational_status is None
                    or (
                        revision.authorization.source_id in self.operational_states
                        and self.operational_states[revision.authorization.source_id].status
                        is operational_status
                    )
                )
                and (
                    operational_observed_before is None
                    or (
                        revision.authorization.source_id in self.operational_states
                        and self.operational_states[revision.authorization.source_id].observed_at
                        <= operational_observed_before
                    )
                )
            )
        )
        return matching[offset : offset + limit], len(matching)


class MemoryOperationalStateRepository:
    def __init__(self, states: tuple[SourceOperationalState, ...] = ()) -> None:
        self.states = {state.source_id: state for state in states}
        self.calls: list[tuple[object, ...]] = []

    async def get_current_many(self, source_ids):
        self.calls.append(source_ids)
        return tuple(self.states[source_id] for source_id in source_ids if source_id in self.states)


class MemoryUnitOfWork:
    def __init__(
        self,
        revisions: tuple[SourceAuthorizationRevision, ...],
        operational_states: tuple[SourceOperationalState, ...] = (),
    ) -> None:
        self.source_authorizations = MemoryAuthorizationRepository(revisions)
        self.source_operational_states = MemoryOperationalStateRepository(operational_states)
        self.source_authorizations.operational_states = self.source_operational_states.states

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

    assert len(result.sources) == 1
    assert result.sources[0].authorization == sources[0]
    assert result.sources[0].operational_state is None
    assert result.total_count == 1
    assert result.limit == 1
    assert result.offset == 0
    assert unit_of_work.source_authorizations.calls == [
        (GovernanceStatus.REVIEW_REQUIRED, 1, 0, None, None, None, None)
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
    assert {item.authorization for item in result.sources} == set(sources)
    assert all(item.operational_state is None for item in result.sources)
    assert result.total_count == 2


@pytest.mark.asyncio
async def test_non_owner_is_rejected_before_registry_is_opened() -> None:
    service = ListSourceGovernance(NeverOpenUnitOfWork(), authorizer())  # type: ignore[arg-type]

    with pytest.raises(SourceGovernancePermissionDenied) as error:
        await service.execute(ListSourceGovernanceQuery(), actor=actor("other-user"))

    assert error.value.reason == "ACTOR_IS_NOT_PROJECT_OWNER"


@pytest.mark.asyncio
async def test_owner_sees_operational_state_separately_from_approval() -> None:
    registered = revision(GovernanceStatus.REVIEW_REQUIRED, "Feed awaiting review")
    state = SourceOperationalState(
        source_id=registered.authorization.source_id,
        status=OperationalStatus.DEGRADED,
        version=3,
        observed_at=datetime.now(UTC),
        observed_by="feed-health-worker",
        change_reason="Feed returned malformed XML.",
    )
    unit_of_work = MemoryUnitOfWork((registered,), (state,))
    service = ListSourceGovernance(unit_of_work, authorizer())

    result = await service.execute(
        ListSourceGovernanceQuery(),
        actor=actor(),
    )

    item = result.sources[0]
    assert item.authorization.authorization.governance_status is GovernanceStatus.REVIEW_REQUIRED
    assert item.operational_state == state
    assert item.operational_state.status is OperationalStatus.DEGRADED


@pytest.mark.asyncio
async def test_owner_can_search_source_names_and_filter_review_deadlines() -> None:
    cutoff = datetime.now(UTC) + timedelta(days=30)
    due_source = revision(GovernanceStatus.REVIEW_REQUIRED, "Opportunity Desk")
    not_due_source = revision(GovernanceStatus.REVIEW_REQUIRED, "Other feed")
    due_source = replace(
        due_source,
        authorization=replace(due_source.authorization, review_due_at=cutoff),
    )
    not_due_source = replace(
        not_due_source,
        authorization=replace(
            not_due_source.authorization,
            review_due_at=cutoff + timedelta(days=1),
        ),
    )
    unit_of_work = MemoryUnitOfWork((due_source, not_due_source))
    service = ListSourceGovernance(unit_of_work, authorizer())

    result = await service.execute(
        ListSourceGovernanceQuery(
            search="  OPPORTUNITY desk ",
            review_due_before=cutoff,
        ),
        actor=actor(),
    )

    assert len(result.sources) == 1
    assert result.sources[0].authorization == due_source
    assert unit_of_work.source_authorizations.calls == [
        (None, 50, 0, "OPPORTUNITY desk", cutoff, None, None)
    ]


@pytest.mark.asyncio
async def test_operational_status_filter_is_independent_and_excludes_unobserved_sources() -> None:
    review_degraded = revision(GovernanceStatus.REVIEW_REQUIRED, "Review queue degraded")
    approved_degraded = revision(GovernanceStatus.APPROVED, "Approved but degraded")
    review_unobserved = revision(GovernanceStatus.REVIEW_REQUIRED, "Review queue not observed")
    states = (
        SourceOperationalState(
            source_id=review_degraded.authorization.source_id,
            status=OperationalStatus.DEGRADED,
            version=2,
            observed_at=datetime.now(UTC),
            observed_by="health-monitor",
            change_reason="Recent connector timeout.",
        ),
        SourceOperationalState(
            source_id=approved_degraded.authorization.source_id,
            status=OperationalStatus.DEGRADED,
            version=1,
            observed_at=datetime.now(UTC),
            observed_by="health-monitor",
            change_reason="Recent connector timeout.",
        ),
    )
    unit_of_work = MemoryUnitOfWork(
        (review_degraded, approved_degraded, review_unobserved),
        states,
    )
    service = ListSourceGovernance(unit_of_work, authorizer())

    result = await service.execute(
        ListSourceGovernanceQuery(
            status=GovernanceStatus.REVIEW_REQUIRED,
            operational_status=OperationalStatus.DEGRADED,
        ),
        actor=actor(),
    )

    assert tuple(item.authorization for item in result.sources) == (review_degraded,)
    assert result.sources[0].operational_state == states[0]
    assert result.total_count == 1
    assert unit_of_work.source_authorizations.calls == [
        (
            GovernanceStatus.REVIEW_REQUIRED,
            50,
            0,
            None,
            None,
            OperationalStatus.DEGRADED,
            None,
        )
    ]


@pytest.mark.asyncio
async def test_operational_observation_cutoff_finds_stale_health_without_inventing_state() -> None:
    stale_source = revision(GovernanceStatus.APPROVED, "Stale but approved")
    fresh_source = revision(GovernanceStatus.APPROVED, "Fresh but approved")
    unobserved_source = revision(GovernanceStatus.APPROVED, "Never observed")
    cutoff = datetime(2026, 12, 20, tzinfo=UTC)
    states = (
        SourceOperationalState(
            source_id=stale_source.authorization.source_id,
            status=OperationalStatus.ENABLED,
            version=1,
            observed_at=cutoff - timedelta(days=1),
            observed_by="health-monitor",
            change_reason="Last successful connector check.",
        ),
        SourceOperationalState(
            source_id=fresh_source.authorization.source_id,
            status=OperationalStatus.ENABLED,
            version=2,
            observed_at=cutoff + timedelta(days=1),
            observed_by="health-monitor",
            change_reason="Recent successful connector check.",
        ),
    )
    unit_of_work = MemoryUnitOfWork(
        (stale_source, fresh_source, unobserved_source),
        states,
    )
    service = ListSourceGovernance(unit_of_work, authorizer())

    result = await service.execute(
        ListSourceGovernanceQuery(operational_observed_before=cutoff),
        actor=actor(),
    )

    assert tuple(item.authorization for item in result.sources) == (stale_source,)
    assert result.sources[0].operational_state == states[0]
    assert result.total_count == 1
