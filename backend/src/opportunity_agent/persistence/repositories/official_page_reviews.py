"""PostgreSQL persistence for bounded official-provider review evidence."""

from datetime import date
from typing import cast
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.domain.official_verification.entities import (
    OfficialOpportunityPageReview,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.persistence.models.official_verification import (
    OfficialOpportunityPageReviewModel,
)


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _value_to_json(value: str | date) -> dict[str, str]:
    """Keep date strings distinguishable from ordinary textual facts in JSONB."""
    if isinstance(value, date):
        result: dict[str, str] = {"value_type": "date", "value": value.isoformat()}
        return result
    result = {"value_type": "str", "value": value}
    return result


def _review_to_model(
    review: OfficialOpportunityPageReview,
) -> OfficialOpportunityPageReviewModel:
    """Serialize only explicit fact quotes and field comparison outcomes, not page HTML."""
    official_assessments = [
        {
            "field_path": assessment.field_path,
            "status": assessment.status.value,
            "reason": assessment.reason,
            "facts": [
                {
                    **_value_to_json(fact.value),
                    "quote": fact.quote,
                    "source_url": fact.source_url,
                    "observed_at": fact.observed_at.isoformat(),
                    "locator": fact.locator,
                }
                for fact in assessment.facts
            ],
        }
        for assessment in review.official_assessments
    ]
    # RSS values are not copied into this table; the source item version and analyzer
    # tuple point back to the existing assertion batch. This avoids duplicate storage.
    comparisons = [
        {
            "field_path": comparison.field_path,
            "status": comparison.status.value,
            "reason": comparison.reason,
        }
        for comparison in review.comparisons
    ]
    return OfficialOpportunityPageReviewModel(
        review_id=_uuid(review.review_id),
        official_source_id=_uuid(review.official_source_id),
        rss_source_id=_uuid(review.rss_source_id),
        source_item_id=_uuid(review.source_item_id),
        source_item_version=review.source_item_version,
        requested_url=review.requested_url,
        expected_hostname=review.expected_hostname,
        final_url=review.final_url,
        fetched_at=review.fetched_at,
        reviewed_at=review.reviewed_at,
        http_status=review.http_status,
        content_type=review.content_type,
        bytes_received=review.bytes_received,
        official_analyzer_version=review.official_analyzer_version,
        rss_analyzer_version=review.rss_analyzer_version,
        rss_prompt_version=review.rss_prompt_version,
        rss_schema_version=review.rss_schema_version,
        official_assessments=official_assessments,
        comparisons=comparisons,
    )


class SqlAlchemyOfficialPageReviewRepository:
    """Append one immutable review record to PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, review: OfficialOpportunityPageReview) -> None:
        if type(review) is not OfficialOpportunityPageReview:
            raise TypeError("Official page review repository accepts only domain review records.")
        self._session.add(_review_to_model(review))
        await self._session.flush()


__all__ = ["SqlAlchemyOfficialPageReviewRepository"]
