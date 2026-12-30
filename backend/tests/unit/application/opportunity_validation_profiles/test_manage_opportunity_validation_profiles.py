"""Tests for owner-authorized validation profile lifecycle management."""

from copy import deepcopy
from datetime import UTC, datetime
from typing import Self
from uuid import uuid4

import pytest

from opportunity_agent.application.contracts.commands import (
    ApproveOpportunityValidationProfileCommand,
    CreateOpportunityValidationProfileDraftCommand,
    RetireOpportunityValidationProfileCommand,
    SubmitOpportunityValidationProfileForReviewCommand,
)
from opportunity_agent.application.contracts.queries.list_opportunity_validation_profile_history import (  # noqa: E501
    ListOpportunityValidationProfileHistoryQuery,
)
from opportunity_agent.application.contracts.queries.list_opportunity_validation_profiles import (
    ListOpportunityValidationProfilesQuery,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernancePermissionDenied,
)
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.opportunity_validation_profiles import (
    ListOpportunityValidationProfileHistory,
    ListOpportunityValidationProfiles,
    ManageOpportunityValidationProfiles,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)
from opportunity_agent.domain.validation.entities.opportunity_validation_rule_set import (
    OpportunityValidationRuleSet,
)
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)

_NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
_OWNER_ISSUER = "https://identity.example.test"
_OWNER_SUBJECT = "eventlink-project-owner"


def _owner() -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=_OWNER_ISSUER,
        subject=_OWNER_SUBJECT,
        authenticated_at=_NOW,
        authentication_method="test-bearer",
    )


def _authorizer() -> ProjectOwnerSourceGovernanceAuthorizer:
    return ProjectOwnerSourceGovernanceAuthorizer(
        owner_issuer=_OWNER_ISSUER,
        owner_subject=_OWNER_SUBJECT,
    )


def _rule_set(version: str = "scholarship-v1") -> OpportunityValidationRuleSet:
    return OpportunityValidationRuleSet(
        category="scholarship",
        version=version,
        required_fields=("opportunity.title", "application.url"),
        critical_fields=("opportunity.title",),
    )


def _create_command(
    *,
    actor: AuthenticatedActor | None = None,
    version: str = "scholarship-v1",
    context_key: str = "general",
) -> CreateOpportunityValidationProfileDraftCommand:
    return CreateOpportunityValidationProfileDraftCommand(
        rule_set=_rule_set(version),
        context_key=context_key,
        actor=actor or _owner(),
        change_reason=f"Draft rule profile {version} for review.",
    )


class MemoryProfileRepository:
    """Append-only in-memory registry with the production repository's key invariants."""

    def __init__(self) -> None:
        self.current: dict[EntityId, OpportunityValidationProfileRevision] = {}
        self.history: dict[EntityId, list[OpportunityValidationProfileRevision]] = {}

    async def get_current(self, profile_id: EntityId, *, for_update: bool = False):
        return self.current.get(profile_id)

    async def list_current_page(
        self,
        *,
        category,
        context_key,
        status,
        limit: int,
        offset: int,
    ):
        items = [
            revision
            for revision in self.current.values()
            if (category is None or revision.rule_set.category == category)
            and (context_key is None or revision.context_key == context_key)
            and (status is None or revision.status is status)
        ]
        items.sort(key=lambda item: (item.rule_set.category, item.context_key, item.profile_id))
        return tuple(items[offset : offset + limit]), len(items)

    async def list_versions(self, profile_id: EntityId, *, limit: int, offset: int):
        history = self.history.get(profile_id, [])
        newest_first = tuple(reversed(history))
        return newest_first[offset : offset + limit], len(history)

    async def add_initial(self, revision: OpportunityValidationProfileRevision) -> None:
        if revision.profile_id in self.current:
            raise RuntimeError("duplicate profile ID")
        identity = (
            revision.rule_set.category,
            revision.context_key,
            revision.rule_set.version,
        )
        if any(
            (
                item.rule_set.category,
                item.context_key,
                item.rule_set.version,
            )
            == identity
            for item in self.current.values()
        ):
            raise RuntimeError("duplicate profile version")
        self.current[revision.profile_id] = revision
        self.history[revision.profile_id] = [revision]

    async def add_revision(
        self,
        revision: OpportunityValidationProfileRevision,
        *,
        expected_previous_revision: int,
    ) -> None:
        current = self.current.get(revision.profile_id)
        if current is None or current.revision != expected_previous_revision:
            raise RuntimeError("stale profile revision")
        if revision.rule_set != current.rule_set or revision.context_key != current.context_key:
            raise RuntimeError("profile rules are immutable")
        if revision.status is OpportunityValidationProfileStatus.APPROVED and any(
            other.profile_id != revision.profile_id
            and other.rule_set.category == revision.rule_set.category
            and other.context_key == revision.context_key
            and other.status is OpportunityValidationProfileStatus.APPROVED
            for other in self.current.values()
        ):
            raise RuntimeError("another approved profile is active")
        self.current[revision.profile_id] = revision
        self.history[revision.profile_id].append(revision)


class MemoryCatalogUnitOfWork:
    """Transaction-like memory UOW with rollback snapshots for profile tests."""

    def __init__(self) -> None:
        self.opportunity_validation_profiles = MemoryProfileRepository()
        self.commit_count = 0
        self.rollback_count = 0
        self._snapshot = None

    async def __aenter__(self) -> Self:
        self._snapshot = deepcopy(self.opportunity_validation_profiles)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if exc_type is not None:
            self.opportunity_validation_profiles = self._snapshot
            self.rollback_count += 1
        self._snapshot = None

    async def commit(self) -> None:
        self.commit_count += 1


class NeverOpenUnitOfWork:
    """Fail a test if a non-owner reaches profile-registry storage."""

    async def __aenter__(self):
        raise AssertionError("unauthorized actor reached the validation profile registry")

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


@pytest.mark.asyncio
async def test_owner_can_create_submit_approve_and_replace_profile_atomically() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    service = ManageOpportunityValidationProfiles(unit_of_work, _authorizer())
    actor = _owner()

    draft = await service.create_draft(_create_command(actor=actor))
    profile_id = draft.revision.profile_id
    assert draft.revision.revision == 1
    assert draft.revision.status is OpportunityValidationProfileStatus.DRAFT
    assert unit_of_work.commit_count == 1

    submitted = await service.submit_for_review(
        SubmitOpportunityValidationProfileForReviewCommand(
            profile_id=profile_id,
            actor=actor,
            change_reason="The required fields and use case are ready for approval.",
        )
    )
    assert submitted.revision.revision == 2
    assert submitted.revision.status is OpportunityValidationProfileStatus.IN_REVIEW

    approved = await service.approve(
        ApproveOpportunityValidationProfileCommand(
            profile_id=profile_id,
            actor=actor,
            change_reason="Reviewed and approved for this category/context.",
        )
    )
    assert approved.revision.revision == 3
    assert approved.revision.status is OpportunityValidationProfileStatus.APPROVED
    assert approved.revision.reviewed_at is not None

    replacement_draft = await service.create_draft(
        _create_command(actor=actor, version="scholarship-v2")
    )
    replacement_id = replacement_draft.revision.profile_id
    await service.submit_for_review(
        SubmitOpportunityValidationProfileForReviewCommand(
            profile_id=replacement_id,
            actor=actor,
            change_reason="Submit the next policy version for review.",
        )
    )
    replacement = await service.approve(
        ApproveOpportunityValidationProfileCommand(
            profile_id=replacement_id,
            actor=actor,
            change_reason="The replacement policy was reviewed and approved.",
        )
    )

    assert replacement.revision.status is OpportunityValidationProfileStatus.APPROVED
    old_current = unit_of_work.opportunity_validation_profiles.current[profile_id]
    assert old_current.status is OpportunityValidationProfileStatus.RETIRED
    assert old_current.revision == 4
    assert old_current.reviewed_at == approved.revision.reviewed_at
    assert [
        item.status for item in unit_of_work.opportunity_validation_profiles.history[profile_id]
    ] == [
        OpportunityValidationProfileStatus.DRAFT,
        OpportunityValidationProfileStatus.IN_REVIEW,
        OpportunityValidationProfileStatus.APPROVED,
        OpportunityValidationProfileStatus.RETIRED,
    ]
    approved_profiles, total = await unit_of_work.opportunity_validation_profiles.list_current_page(
        category="scholarship",
        context_key="general",
        status=OpportunityValidationProfileStatus.APPROVED,
        limit=10,
        offset=0,
    )
    assert total == 1
    assert approved_profiles[0].profile_id == replacement_id


@pytest.mark.asyncio
async def test_non_owner_is_rejected_before_any_registry_access() -> None:
    non_owner = AuthenticatedActor(
        issuer=_OWNER_ISSUER,
        subject="another-user",
        authenticated_at=_NOW,
        authentication_method="test-bearer",
    )
    service = ManageOpportunityValidationProfiles(NeverOpenUnitOfWork(), _authorizer())

    with pytest.raises(SourceGovernancePermissionDenied):
        await service.create_draft(_create_command(actor=non_owner))

    with pytest.raises(SourceGovernancePermissionDenied):
        await service.approve(
            ApproveOpportunityValidationProfileCommand(
                profile_id=EntityId(uuid4()),
                actor=non_owner,
                change_reason="Unauthorized approval.",
            )
        )


@pytest.mark.asyncio
async def test_missing_profile_returns_application_not_found() -> None:
    service = ManageOpportunityValidationProfiles(MemoryCatalogUnitOfWork(), _authorizer())

    with pytest.raises(ApplicationResourceNotFound):
        await service.submit_for_review(
            SubmitOpportunityValidationProfileForReviewCommand(
                profile_id=EntityId(uuid4()),
                actor=_owner(),
                change_reason="Profile does not exist.",
            )
        )


@pytest.mark.asyncio
async def test_approval_without_submission_is_rejected_and_transaction_rolls_back() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    service = ManageOpportunityValidationProfiles(unit_of_work, _authorizer())
    draft = await service.create_draft(_create_command())

    with pytest.raises(InvariantViolation, match="expected IN_REVIEW"):
        await service.approve(
            ApproveOpportunityValidationProfileCommand(
                profile_id=draft.revision.profile_id,
                actor=_owner(),
                change_reason="Cannot skip the review state.",
            )
        )

    current = await unit_of_work.opportunity_validation_profiles.get_current(
        draft.revision.profile_id
    )
    assert current is not None
    assert current.revision == 1
    assert current.status is OpportunityValidationProfileStatus.DRAFT
    assert unit_of_work.commit_count == 1
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_owner_can_retire_approved_profile() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    service = ManageOpportunityValidationProfiles(unit_of_work, _authorizer())
    draft = await service.create_draft(_create_command())
    await service.submit_for_review(
        SubmitOpportunityValidationProfileForReviewCommand(
            profile_id=draft.revision.profile_id,
            actor=_owner(),
            change_reason="Submit for review.",
        )
    )
    await service.approve(
        ApproveOpportunityValidationProfileCommand(
            profile_id=draft.revision.profile_id,
            actor=_owner(),
            change_reason="Approve profile.",
        )
    )

    retired = await service.retire(
        RetireOpportunityValidationProfileCommand(
            profile_id=draft.revision.profile_id,
            actor=_owner(),
            change_reason="Policy no longer applies to the use case.",
        )
    )

    assert retired.revision.status is OpportunityValidationProfileStatus.RETIRED
    assert retired.revision.revision == 4


@pytest.mark.asyncio
async def test_owner_can_list_current_profiles_and_immutable_history() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    authorizer = _authorizer()
    manager = ManageOpportunityValidationProfiles(unit_of_work, authorizer)
    actor = _owner()
    draft = await manager.create_draft(_create_command(actor=actor))
    profile_id = draft.revision.profile_id
    await manager.submit_for_review(
        SubmitOpportunityValidationProfileForReviewCommand(
            profile_id=profile_id,
            actor=actor,
            change_reason="Submit the first profile definition.",
        )
    )
    await manager.approve(
        ApproveOpportunityValidationProfileCommand(
            profile_id=profile_id,
            actor=actor,
            change_reason="Approve the reviewed profile.",
        )
    )

    listing = await ListOpportunityValidationProfiles(unit_of_work, authorizer).execute(
        ListOpportunityValidationProfilesQuery(
            category=" SCHOLARSHIP ",
            context_key=" GENERAL ",
            status=OpportunityValidationProfileStatus.APPROVED,
        ),
        actor=actor,
    )
    assert listing.total_count == 1
    assert listing.profiles[0].profile_id == profile_id

    history = await ListOpportunityValidationProfileHistory(unit_of_work, authorizer).execute(
        ListOpportunityValidationProfileHistoryQuery(profile_id=profile_id),
        actor=actor,
    )
    assert history.total_count == 3
    assert [revision.revision for revision in history.revisions] == [3, 2, 1]


@pytest.mark.asyncio
async def test_profile_registry_read_requires_owner_permission() -> None:
    non_owner = AuthenticatedActor(
        issuer=_OWNER_ISSUER,
        subject="another-user",
        authenticated_at=_NOW,
        authentication_method="test-bearer",
    )
    unit_of_work = NeverOpenUnitOfWork()
    authorizer = _authorizer()

    with pytest.raises(SourceGovernancePermissionDenied):
        await ListOpportunityValidationProfiles(unit_of_work, authorizer).execute(
            ListOpportunityValidationProfilesQuery(),
            actor=non_owner,
        )
    with pytest.raises(SourceGovernancePermissionDenied):
        await ListOpportunityValidationProfileHistory(unit_of_work, authorizer).execute(
            ListOpportunityValidationProfileHistoryQuery(profile_id=EntityId(uuid4())),
            actor=non_owner,
        )


def test_profile_query_rejects_invalid_pagination_and_status() -> None:
    with pytest.raises(ValueError, match="page size"):
        ListOpportunityValidationProfilesQuery(limit=0)
    with pytest.raises(ValueError, match="offset"):
        ListOpportunityValidationProfilesQuery(offset=-1)
    with pytest.raises(ValueError, match="category filter"):
        ListOpportunityValidationProfilesQuery(category="  ")
