"""Serialization and PostgreSQL mapping tests for official page review records."""

from datetime import UTC, date, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.official_verification.entities import (
    OfficialFactComparisonStatus,
    OfficialOpportunityPageReview,
    OfficialPageFact,
    OfficialPageFactAssessment,
    OfficialPageFactComparison,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.persistence.models import Base, OfficialOpportunityPageReviewModel
from opportunity_agent.persistence.repositories.official_page_reviews import (
    SqlAlchemyOfficialPageReviewRepository,
    _review_to_model,
)
from opportunity_agent.persistence.transactions.official_page_review_unit_of_work import (
    SqlAlchemyOfficialPageReviewUnitOfWork,
)

NOW = datetime(2026, 12, 24, 7, 0, tzinfo=UTC)


def make_review() -> OfficialOpportunityPageReview:
    official_source_id = new_entity_id()
    rss_source_id = new_entity_id()
    source_item_id = new_entity_id()
    deadline_fact = OfficialPageFact(
        field_path="application.deadline",
        value=date(2027, 3, 15),
        quote="Application deadline: 15 March 2027",
        source_url="https://provider.example/opportunity",
        observed_at=NOW - timedelta(minutes=1),
        locator="body_text",
    )
    official_assessments = (
        OfficialPageFactAssessment(
            field_path="application.deadline",
            status=AssertionStatus.EXPLICIT,
            facts=(deadline_fact,),
        ),
        OfficialPageFactAssessment(
            field_path="funding.description",
            status=AssertionStatus.MISSING,
            reason="not_explicitly_labelled_on_provider_page",
        ),
    )
    comparisons = (
        OfficialPageFactComparison(
            field_path="application.deadline",
            status=OfficialFactComparisonStatus.MATCH,
            rss_value=date(2027, 3, 15),
            official_value=date(2027, 3, 15),
            reason="normalized_explicit_values_match",
        ),
    )
    return OfficialOpportunityPageReview.create(
        official_source_id=official_source_id,
        rss_source_id=rss_source_id,
        source_item_id=source_item_id,
        source_item_version=2,
        requested_url="https://provider.example/opportunity",
        expected_hostname="provider.example",
        final_url="https://provider.example/opportunity",
        fetched_at=NOW - timedelta(minutes=1),
        reviewed_at=NOW,
        http_status=200,
        content_type="text/html",
        bytes_received=8192,
        official_analyzer_version="official-provider-labelled-facts-v1",
        rss_analyzer_version="rss-labelled-metadata-v1",
        rss_prompt_version="not_applicable_deterministic_extractor",
        rss_schema_version="rss-opportunity-assertions-v1",
        official_assessments=official_assessments,
        comparisons=comparisons,
    )


def test_review_serialization_keeps_quotes_but_not_full_page_or_duplicate_rss_values() -> None:
    review = make_review()
    model = _review_to_model(review)

    assert model.review_id == UUID(str(review.review_id))
    assert model.official_source_id == UUID(str(review.official_source_id))
    assert model.rss_source_id == UUID(str(review.rss_source_id))
    assert model.source_item_version == 2
    assert model.official_assessments[0]["field_path"] == "application.deadline"
    persisted_fact = model.official_assessments[0]["facts"][0]
    assert persisted_fact["value_type"] == "date"
    assert persisted_fact["value"] == "2027-03-15"
    assert persisted_fact["quote"] == "Application deadline: 15 March 2027"
    assert model.comparisons == [
        {
            "field_path": "application.deadline",
            "status": "match",
            "reason": "normalized_explicit_values_match",
        }
    ]
    assert "rss_value" not in model.comparisons[0]
    assert "visible_text" not in model.__table__.columns
    assert "html" not in model.__table__.columns


@pytest.mark.asyncio
async def test_repository_add_flushes_one_immutable_review_record() -> None:
    class FakeSession:
        def __init__(self) -> None:
            self.added = []
            self.flush = AsyncMock()

        def add(self, model) -> None:
            self.added.append(model)

    session = FakeSession()
    review = make_review()

    await SqlAlchemyOfficialPageReviewRepository(session).add(review)

    assert len(session.added) == 1
    assert isinstance(session.added[0], OfficialOpportunityPageReviewModel)
    assert session.added[0].review_id == UUID(str(review.review_id))
    session.flush.assert_awaited_once()


def test_official_page_review_table_uses_source_fks_and_bounded_jsonb() -> None:
    table = OfficialOpportunityPageReviewModel.__table__
    ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))

    assert "JSONB" in ddl
    assert "FOREIGN KEY(official_source_id)" in ddl
    assert "FOREIGN KEY(rss_source_id)" in ddl
    assert "FOREIGN KEY(source_item_id, source_item_version)" in ddl
    assert "CHECK (official_source_id <> rss_source_id)" in ddl
    assert "CHECK (http_status = 200)" in ddl
    assert "CHECK (reviewed_at >= fetched_at)" in ddl
    assert "requested_url LIKE 'https://%%'" in ddl
    assert "official_assessments JSONB NOT NULL" in ddl
    assert "comparisons JSONB NOT NULL" in ddl
    assert "visible_text" not in table.c
    assert "raw_html" not in table.c
    assert "ix_official_page_reviews_provider_source_reviewed" in {
        index.name for index in table.indexes
    }


def test_review_table_is_registered_in_shared_metadata() -> None:
    assert "official_opportunity_page_reviews" in Base.metadata.tables


@pytest.mark.asyncio
async def test_unit_of_work_commits_or_rolls_back_as_one_transaction() -> None:
    class FakeSession:
        def __init__(self) -> None:
            self.begin = AsyncMock()
            self.commit = AsyncMock()
            self.rollback = AsyncMock()
            self.close = AsyncMock()
            self.added = []
            self.flush = AsyncMock()

        def add(self, model) -> None:
            self.added.append(model)

    session = FakeSession()

    class Factory:
        def __call__(self):
            return session

    uow = SqlAlchemyOfficialPageReviewUnitOfWork(Factory())
    async with uow as transaction:
        await transaction.official_page_reviews.add(make_review())
        await transaction.commit()

    session.begin.assert_awaited_once()
    session.commit.assert_awaited_once()
    session.rollback.assert_not_awaited()
    session.close.assert_awaited_once()

    rollback_session = FakeSession()
    rollback_uow = SqlAlchemyOfficialPageReviewUnitOfWork(lambda: rollback_session)
    async with rollback_uow:
        pass
    rollback_session.rollback.assert_awaited_once()
    rollback_session.close.assert_awaited_once()
