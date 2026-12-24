"""SQLAlchemy repository for append-only opportunity page inspection and review records."""

from typing import cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageReviewDecision,
    OpportunityPageVerification,
    PageInspectionStatus,
    PageReviewDecisionType,
)
from opportunity_agent.domain.shared.errors import DomainError
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.persistence.errors import PersistenceMappingError
from opportunity_agent.persistence.models.page_verification import (
    OpportunityPageReviewDecisionModel,
    OpportunityPageVerificationModel,
)


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _verification_to_model(
    verification: OpportunityPageVerification,
) -> OpportunityPageVerificationModel:
    return OpportunityPageVerificationModel(
        verification_id=_uuid(verification.verification_id),
        opportunity_id=_uuid(verification.opportunity_id),
        opportunity_version=verification.opportunity_version,
        requested_url=verification.requested_url,
        destination_host=verification.destination_host,
        operator_source_id=(
            _uuid(verification.operator_source_id)
            if verification.operator_source_id is not None
            else None
        ),
        page_source_item_id=(
            _uuid(verification.page_source_item_id)
            if verification.page_source_item_id is not None
            else None
        ),
        page_source_item_version=verification.page_source_item_version,
        status=verification.status.value,
        status_reason=verification.status_reason,
        observed_at=verification.observed_at,
    )


def opportunity_page_verification_from_model(
    model: OpportunityPageVerificationModel,
) -> OpportunityPageVerification:
    """Restore and validate one immutable inspection observation."""
    try:
        return OpportunityPageVerification(
            verification_id=EntityId(model.verification_id),
            opportunity_id=EntityId(model.opportunity_id),
            opportunity_version=model.opportunity_version,
            requested_url=model.requested_url,
            destination_host=model.destination_host,
            operator_source_id=(
                EntityId(model.operator_source_id) if model.operator_source_id is not None else None
            ),
            page_source_item_id=(
                EntityId(model.page_source_item_id)
                if model.page_source_item_id is not None
                else None
            ),
            page_source_item_version=model.page_source_item_version,
            status=PageInspectionStatus(model.status),
            status_reason=model.status_reason,
            observed_at=model.observed_at,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored opportunity page verification cannot be reconstructed."
        ) from error


def _review_decision_to_model(
    decision: OpportunityPageReviewDecision,
) -> OpportunityPageReviewDecisionModel:
    return OpportunityPageReviewDecisionModel(
        decision_id=_uuid(decision.decision_id),
        verification_id=_uuid(decision.verification_id),
        decision=decision.decision.value,
        reviewer_reference=decision.reviewer_reference,
        rationale=decision.rationale,
        decided_at=decision.decided_at,
    )


def opportunity_page_review_decision_from_model(
    model: OpportunityPageReviewDecisionModel,
) -> OpportunityPageReviewDecision:
    """Restore and validate one immutable human review decision."""
    try:
        return OpportunityPageReviewDecision(
            decision_id=EntityId(model.decision_id),
            verification_id=EntityId(model.verification_id),
            decision=PageReviewDecisionType(model.decision),
            reviewer_reference=model.reviewer_reference,
            rationale=model.rationale,
            decided_at=model.decided_at,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored opportunity page review decision cannot be reconstructed."
        ) from error


class SqlAlchemyOpportunityPageVerificationRepository:
    """Append-only observations and review decisions on one catalog session."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_verification(self, verification: OpportunityPageVerification) -> None:
        """Append one immutable automated inspection outcome."""
        self._session.add(_verification_to_model(verification))
        await self._session.flush()

    async def get_verification(
        self,
        verification_id: EntityId,
    ) -> OpportunityPageVerification | None:
        """Return one exact immutable page inspection."""
        result = await self._session.execute(
            select(OpportunityPageVerificationModel).where(
                OpportunityPageVerificationModel.verification_id == _uuid(verification_id)
            )
        )
        model = result.scalar_one_or_none()
        return opportunity_page_verification_from_model(model) if model is not None else None

    async def add_review_decision(self, decision: OpportunityPageReviewDecision) -> None:
        """Append a human review without updating or deleting prior decisions."""
        self._session.add(_review_decision_to_model(decision))
        await self._session.flush()

    async def get_latest_review_decision(
        self,
        verification_id: EntityId,
    ) -> OpportunityPageReviewDecision | None:
        """Return the newest human decision using a stable UUID tie-breaker."""
        result = await self._session.execute(
            select(OpportunityPageReviewDecisionModel)
            .where(OpportunityPageReviewDecisionModel.verification_id == _uuid(verification_id))
            .order_by(
                OpportunityPageReviewDecisionModel.decided_at.desc(),
                OpportunityPageReviewDecisionModel.decision_id.desc(),
            )
            .limit(1)
        )
        model = result.scalar_one_or_none()
        return opportunity_page_review_decision_from_model(model) if model is not None else None

    async def list_for_opportunity(
        self,
        opportunity_id: EntityId,
        *,
        limit: int,
        offset: int,
    ) -> tuple[OpportunityPageVerification, ...]:
        """List recent observations without exposing unbounded history queries."""
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ValueError("Page verification list limit must be between 1 and 200.")
        if type(offset) is not int or not 0 <= offset <= 1_000_000:
            raise ValueError("Page verification list offset must be between 0 and 1000000.")
        result = await self._session.execute(
            select(OpportunityPageVerificationModel)
            .where(OpportunityPageVerificationModel.opportunity_id == _uuid(opportunity_id))
            .order_by(
                OpportunityPageVerificationModel.observed_at.desc(),
                OpportunityPageVerificationModel.verification_id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        return tuple(
            opportunity_page_verification_from_model(model) for model in result.scalars().all()
        )
