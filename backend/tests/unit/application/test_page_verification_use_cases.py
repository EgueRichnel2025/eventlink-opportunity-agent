"""Application tests for machine inspection persistence and human review authorization."""

from datetime import UTC, datetime
from types import TracebackType
from typing import Self, cast

import pytest

from opportunity_agent.application.contracts.commands import (
    list_opportunity_page_verifications,
    record_opportunity_page_review_decision,
)
from opportunity_agent.application.contracts.commands.record_opportunity_page_verification import (
    RecordOpportunityPageVerificationCommand,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernanceTransitionDenied,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.application.use_cases.page_verification import (
    ListOpportunityPageVerifications,
    RecordOpportunityPageReviewDecision,
    RecordOpportunityPageVerification,
)
from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageReviewDecision,
    OpportunityPageVerification,
    PageInspectionStatus,
    PageReviewDecisionType,
)
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id

NOW = datetime(2026, 12, 24, 17, 0, tzinfo=UTC)


class MemoryPageVerificationRepository:
    """Simple append-only storage used by use-case tests."""

    def __init__(self) -> None:
        self.verifications: dict[EntityId, OpportunityPageVerification] = {}
        self.decisions: list[OpportunityPageReviewDecision] = []

    async def add_verification(self, item: OpportunityPageVerification) -> None:
        self.verifications[item.verification_id] = item

    async def get_verification(
        self,
        verification_id: EntityId,
    ) -> OpportunityPageVerification | None:
        return self.verifications.get(verification_id)

    async def add_review_decision(self, item: OpportunityPageReviewDecision) -> None:
        self.decisions.append(item)

    async def get_latest_review_decision(
        self,
        verification_id: EntityId,
    ) -> OpportunityPageReviewDecision | None:
        items = [item for item in self.decisions if item.verification_id == verification_id]
        return max(items, key=lambda item: item.decided_at) if items else None

    async def list_for_opportunity(
        self,
        opportunity_id: EntityId,
        *,
        limit: int,
        offset: int,
    ) -> tuple[OpportunityPageVerification, ...]:
        items = [
            item for item in self.verifications.values() if item.opportunity_id == opportunity_id
        ]
        return tuple(items[offset : offset + limit])


class MemoryPageVerificationUnitOfWork:
    """Transaction boundary recording explicit commits."""

    def __init__(self) -> None:
        self.page_verifications = MemoryPageVerificationRepository()
        self.commit_count = 0
        self.rollback_count = 0

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            self.rollback_count += 1

    async def commit(self) -> None:
        self.commit_count += 1


class AllowPageReviewer:
    """Capture the permission requested from the configured owner authorizer."""

    def __init__(self) -> None:
        self.permissions: list[SourceGovernancePermission] = []

    def require_permission(
        self,
        actor: AuthenticatedActor,
        permission: SourceGovernancePermission,
    ) -> None:
        self.permissions.append(permission)


def actor() -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer="https://identity.example",
        subject="project-owner",
        authenticated_at=NOW,
        authentication_method="oidc",
    )


def verification(
    *,
    status: PageInspectionStatus = PageInspectionStatus.UNCONFIRMED,
) -> OpportunityPageVerification:
    successful = status is PageInspectionStatus.UNCONFIRMED
    return OpportunityPageVerification.create(
        opportunity_id=new_entity_id(),
        opportunity_version=4,
        requested_url="https://funder.example/apply",
        destination_host="funder.example",
        operator_source_id=new_entity_id() if successful else None,
        page_source_item_id=new_entity_id() if successful else None,
        page_source_item_version=1 if successful else None,
        status=status,
        status_reason="TEST_OBSERVATION",
        observed_at=NOW,
    )


@pytest.mark.asyncio
async def test_record_verification_persists_machine_status_in_own_transaction() -> None:
    uow = MemoryPageVerificationUnitOfWork()
    command = RecordOpportunityPageVerificationCommand(
        opportunity_id=new_entity_id(),
        opportunity_version=3,
        requested_url="https://funder.example/apply",
        destination_host="FUNDER.EXAMPLE.",
        operator_source_id=None,
        page_source_item_id=None,
        page_source_item_version=None,
        status=PageInspectionStatus.AMBIGUOUS,
        status_reason="NO_APPROVED_OPERATOR_SOURCE",
    )

    result = await RecordOpportunityPageVerification(cast(CatalogUnitOfWork, uow)).execute(command)

    stored = uow.page_verifications.verifications[result.verification.verification_id]
    assert stored == result.verification
    assert stored.status is PageInspectionStatus.AMBIGUOUS
    assert stored.destination_host == "funder.example"
    assert stored.observed_at.tzinfo is UTC
    assert uow.commit_count == 1


@pytest.mark.asyncio
async def test_page_review_requires_owner_permission_and_records_actor_reference() -> None:
    uow = MemoryPageVerificationUnitOfWork()
    observation = verification()
    await uow.page_verifications.add_verification(observation)
    authorizer = AllowPageReviewer()
    reviewer = actor()

    result = await RecordOpportunityPageReviewDecision(
        cast(CatalogUnitOfWork, uow),
        authorizer,
    ).execute(
        record_opportunity_page_review_decision.RecordOpportunityPageReviewDecisionCommand(
            verification_id=observation.verification_id,
            decision=PageReviewDecisionType.CONFIRMED,
            actor=reviewer,
            rationale="Official programme details were independently checked.",
        )
    )

    assert authorizer.permissions == [SourceGovernancePermission.REVIEW_OPPORTUNITY_PAGE]
    assert result.decision.verification_id == observation.verification_id
    assert result.decision.decision is PageReviewDecisionType.CONFIRMED
    assert result.decision.reviewer_reference == reviewer.audit_reference
    assert uow.page_verifications.decisions == [result.decision]
    assert uow.commit_count == 1


@pytest.mark.asyncio
async def test_page_review_cannot_confirm_inaccessible_or_ambiguous_observation() -> None:
    uow = MemoryPageVerificationUnitOfWork()
    observation = verification(status=PageInspectionStatus.INACCESSIBLE)
    await uow.page_verifications.add_verification(observation)
    authorizer = AllowPageReviewer()

    with pytest.raises(SourceGovernanceTransitionDenied) as error:
        await RecordOpportunityPageReviewDecision(
            cast(CatalogUnitOfWork, uow),
            authorizer,
        ).execute(
            record_opportunity_page_review_decision.RecordOpportunityPageReviewDecisionCommand(
                verification_id=observation.verification_id,
                decision=PageReviewDecisionType.CONFIRMED,
                actor=actor(),
                rationale="Attempted review.",
            )
        )

    assert error.value.reason == "ONLY_SUCCESSFUL_UNCONFIRMED_PAGE_INSPECTIONS_CAN_BE_REVIEWED"
    assert uow.page_verifications.decisions == []
    assert uow.commit_count == 0
    assert uow.rollback_count == 1


@pytest.mark.asyncio
async def test_page_review_rejects_missing_observation() -> None:
    uow = MemoryPageVerificationUnitOfWork()
    authorizer = AllowPageReviewer()

    with pytest.raises(ApplicationResourceNotFound):
        await RecordOpportunityPageReviewDecision(
            cast(CatalogUnitOfWork, uow),
            authorizer,
        ).execute(
            record_opportunity_page_review_decision.RecordOpportunityPageReviewDecisionCommand(
                verification_id=new_entity_id(),
                decision=PageReviewDecisionType.NEEDS_MORE_EVIDENCE,
                actor=actor(),
                rationale="Cannot review a missing observation.",
            )
        )

    assert uow.commit_count == 0
    assert uow.rollback_count == 1


@pytest.mark.asyncio
async def test_list_page_verifications_requires_view_permission_and_includes_latest_decision() -> (
    None
):
    uow = MemoryPageVerificationUnitOfWork()
    observation = verification()
    await uow.page_verifications.add_verification(observation)
    decision = OpportunityPageReviewDecision.create(
        verification_id=observation.verification_id,
        decision=PageReviewDecisionType.NEEDS_MORE_EVIDENCE,
        reviewer_reference="owner:reviewer-01",
        rationale="The page is relevant but the application endpoint needs confirmation.",
        decided_at=NOW,
    )
    await uow.page_verifications.add_review_decision(decision)
    authorizer = AllowPageReviewer()

    result = await ListOpportunityPageVerifications(
        cast(CatalogUnitOfWork, uow),
        authorizer,
    ).execute(
        list_opportunity_page_verifications.ListOpportunityPageVerificationsCommand(
            opportunity_id=observation.opportunity_id,
            actor=actor(),
            limit=25,
            offset=0,
        )
    )

    assert authorizer.permissions == [
        SourceGovernancePermission.VIEW_OPPORTUNITY_PAGE_VERIFICATIONS
    ]
    assert len(result.items) == 1
    assert result.items[0].verification == observation
    assert result.items[0].latest_review_decision == decision
    assert uow.commit_count == 1
