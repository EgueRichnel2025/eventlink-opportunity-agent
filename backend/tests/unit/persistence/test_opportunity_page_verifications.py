"""Persistence tests for immutable page observations and human review decisions."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageReviewDecision,
    OpportunityPageVerification,
    PageInspectionStatus,
    PageReviewDecisionType,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.persistence.errors import PersistenceMappingError
from opportunity_agent.persistence.models.page_verification import (
    OpportunityPageReviewDecisionModel,
    OpportunityPageVerificationModel,
)
from opportunity_agent.persistence.repositories.opportunity_page_verifications import (
    SqlAlchemyOpportunityPageVerificationRepository,
    opportunity_page_review_decision_from_model,
    opportunity_page_verification_from_model,
)

NOW = datetime(2026, 12, 24, 17, 0, tzinfo=UTC)


def verification(
    *,
    status: PageInspectionStatus = PageInspectionStatus.UNCONFIRMED,
) -> OpportunityPageVerification:
    operator_id = new_entity_id() if status is not PageInspectionStatus.AMBIGUOUS else None
    page_item_id = new_entity_id() if status is PageInspectionStatus.UNCONFIRMED else None
    return OpportunityPageVerification.create(
        opportunity_id=new_entity_id(),
        opportunity_version=2,
        requested_url="https://funder.example/apply",
        destination_host="funder.example",
        operator_source_id=operator_id,
        page_source_item_id=page_item_id,
        page_source_item_version=1 if page_item_id is not None else None,
        status=status,
        status_reason="TEST_OBSERVATION_REASON",
        observed_at=NOW,
    )


def review_decision(
    *,
    verification_id=None,
    decision: PageReviewDecisionType = PageReviewDecisionType.CONFIRMED,
) -> OpportunityPageReviewDecision:
    return OpportunityPageReviewDecision.create(
        verification_id=verification_id or new_entity_id(),
        decision=decision,
        reviewer_reference="owner:reviewer-17",
        rationale="Reviewed against the provider's official programme information.",
        decided_at=NOW,
    )


def verification_model(item: OpportunityPageVerification) -> OpportunityPageVerificationModel:
    return OpportunityPageVerificationModel(
        verification_id=item.verification_id,
        opportunity_id=item.opportunity_id,
        opportunity_version=item.opportunity_version,
        requested_url=item.requested_url,
        destination_host=item.destination_host,
        operator_source_id=item.operator_source_id,
        page_source_item_id=item.page_source_item_id,
        page_source_item_version=item.page_source_item_version,
        status=item.status.value,
        status_reason=item.status_reason,
        observed_at=item.observed_at,
    )


def review_model(item: OpportunityPageReviewDecision) -> OpportunityPageReviewDecisionModel:
    return OpportunityPageReviewDecisionModel(
        decision_id=item.decision_id,
        verification_id=item.verification_id,
        decision=item.decision.value,
        reviewer_reference=item.reviewer_reference,
        rationale=item.rationale,
        decided_at=item.decided_at,
    )


def test_verification_model_mapping_round_trips_successful_observation() -> None:
    original = verification()

    restored = opportunity_page_verification_from_model(verification_model(original))

    assert restored == original
    assert restored.status is PageInspectionStatus.UNCONFIRMED


@pytest.mark.parametrize(
    "status",
    [
        PageInspectionStatus.INACCESSIBLE,
        PageInspectionStatus.AMBIGUOUS,
        PageInspectionStatus.BLOCKED,
    ],
)
def test_verification_model_mapping_round_trips_non_success_statuses(
    status: PageInspectionStatus,
) -> None:
    original = verification(status=status)

    restored = opportunity_page_verification_from_model(verification_model(original))

    assert restored == original


def test_verification_mapping_rejects_invalid_stored_status() -> None:
    model = verification_model(verification())
    model.status = "CONFIRMED"

    with pytest.raises(PersistenceMappingError):
        opportunity_page_verification_from_model(model)


def test_human_review_mapping_round_trips() -> None:
    original = review_decision()

    restored = opportunity_page_review_decision_from_model(review_model(original))

    assert restored == original


def test_review_mapping_rejects_invalid_human_reviewer() -> None:
    model = review_model(review_decision())
    model.reviewer_reference = " "

    with pytest.raises(PersistenceMappingError):
        opportunity_page_review_decision_from_model(model)


@pytest.mark.asyncio
async def test_add_verification_appends_immutable_model_and_flushes() -> None:
    item = verification()
    session = SimpleNamespace(add=Mock(), flush=AsyncMock())

    await SqlAlchemyOpportunityPageVerificationRepository(session).add_verification(item)

    stored = session.add.call_args.args[0]
    assert isinstance(stored, OpportunityPageVerificationModel)
    assert stored.verification_id == item.verification_id
    assert stored.status == "UNCONFIRMED"
    assert stored.operator_source_id == item.operator_source_id
    assert stored.page_source_item_id == item.page_source_item_id
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_add_review_decision_appends_immutable_model_and_flushes() -> None:
    item = review_decision()
    session = SimpleNamespace(add=Mock(), flush=AsyncMock())

    await SqlAlchemyOpportunityPageVerificationRepository(session).add_review_decision(item)

    stored = session.add.call_args.args[0]
    assert isinstance(stored, OpportunityPageReviewDecisionModel)
    assert stored.verification_id == item.verification_id
    assert stored.decision == "CONFIRMED"
    assert stored.reviewer_reference == item.reviewer_reference
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_verification_reads_and_maps_one_observation() -> None:
    item = verification()
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(
                scalar_one_or_none=Mock(return_value=verification_model(item))
            )
        )
    )

    restored = await SqlAlchemyOpportunityPageVerificationRepository(session).get_verification(
        item.verification_id
    )

    assert restored == item


@pytest.mark.asyncio
async def test_get_latest_review_decision_orders_by_timestamp_and_stable_id() -> None:
    item = review_decision()
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=review_model(item)))
        )
    )

    restored = await SqlAlchemyOpportunityPageVerificationRepository(
        session
    ).get_latest_review_decision(item.verification_id)

    assert restored == item
    sql = str(session.execute.await_args.args[0])
    assert "ORDER BY opportunity_page_review_decisions.decided_at DESC" in sql
    assert "opportunity_page_review_decisions.decision_id DESC" in sql


@pytest.mark.asyncio
async def test_list_for_opportunity_uses_bounded_deterministic_pagination() -> None:
    item = verification()
    scalars = SimpleNamespace(all=Mock(return_value=[verification_model(item)]))
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalars=Mock(return_value=scalars)))
    )

    result = await SqlAlchemyOpportunityPageVerificationRepository(session).list_for_opportunity(
        item.opportunity_id,
        limit=20,
        offset=40,
    )

    assert result == (item,)
    sql = str(session.execute.await_args.args[0])
    assert "ORDER BY opportunity_page_verifications.observed_at DESC" in sql
    assert "LIMIT" in sql
    assert "OFFSET" in sql


@pytest.mark.asyncio
async def test_list_for_opportunity_rejects_unbounded_or_invalid_pagination() -> None:
    session = SimpleNamespace(execute=AsyncMock())
    repository = SqlAlchemyOpportunityPageVerificationRepository(session)

    with pytest.raises(ValueError, match="limit"):
        await repository.list_for_opportunity(new_entity_id(), limit=201, offset=0)
    with pytest.raises(ValueError, match="offset"):
        await repository.list_for_opportunity(new_entity_id(), limit=10, offset=-1)

    session.execute.assert_not_awaited()
