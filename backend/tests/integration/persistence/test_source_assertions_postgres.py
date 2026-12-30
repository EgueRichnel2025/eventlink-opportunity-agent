"""Real PostgreSQL coverage for idempotent assertion and evidence persistence."""

from __future__ import annotations

import asyncio
import os
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from alembic import command as alembic_command
from alembic.config import Config
from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url

from opportunity_agent.domain.assertions import (
    AssertionStatus,
    Evidence,
    EvidenceLocator,
    EvidenceLocatorKind,
    ExtractedAssertion,
    FieldAssertionAssessment,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.errors import PersistenceMappingError
from opportunity_agent.persistence.models.matching import MatchResolutionEvidenceChangeModel
from opportunity_agent.persistence.repositories.catalog import SqlAlchemySourceItemRepository
from opportunity_agent.persistence.repositories.source_assertions import (
    SqlAlchemySourceAssertionRepository,
)

BACKEND_ROOT = Path(__file__).resolve().parents[3]
ANALYZER = "integration-extractor-v1"
PROMPT = "structured-test-v1"
SCHEMA = "assertions-test-v1"


def make_assertion(
    item: SourceItem,
    *,
    field_path: str,
    value: str | int | Decimal | bool | date | datetime | tuple[str, ...],
    status: AssertionStatus = AssertionStatus.EXPLICIT,
    inference_rule: str | None = None,
) -> ExtractedAssertion:
    observed = str(value)
    evidence = Evidence.capture(
        source_item_id=item.source_item_id,
        source_item_version=item.version,
        locator=EvidenceLocator(
            kind=EvidenceLocatorKind.JSON_POINTER,
            locator=f"/{field_path.replace('.', '/')}",
        ),
        observed_value=observed,
        at=item.retrieved_at,
    )
    return ExtractedAssertion.create(
        source_item_id=item.source_item_id,
        source_item_version=item.version,
        field_path=field_path,
        value=value,
        status=status,
        evidence=(evidence,),
        confidence=Decimal("0.875123456789012345"),
        analyzer_version=ANALYZER,
        prompt_version=PROMPT,
        schema_version=SCHEMA,
        extracted_at=item.retrieved_at,
        inference_rule=inference_rule,
    )


@pytest.mark.asyncio
async def test_postgres_assertions_round_trip_evidence_and_are_idempotent() -> None:
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )

    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated database whose name ends in _test."
        )
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("PostgreSQL integration tests require the Psycopg 3 driver.")

    alembic_config = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    serialized_url = url.render_as_string(hide_password=False)
    alembic_config.set_main_option("sqlalchemy.url", serialized_url.replace("%", "%%"))
    previous_migration_url = os.environ.get("EVENTLINK_DATABASE_URL")
    os.environ["EVENTLINK_DATABASE_URL"] = serialized_url
    try:
        await asyncio.to_thread(alembic_command.upgrade, alembic_config, "head")
    finally:
        if previous_migration_url is None:
            os.environ.pop("EVENTLINK_DATABASE_URL", None)
        else:
            os.environ["EVENTLINK_DATABASE_URL"] = previous_migration_url

    engine = create_postgres_async_engine(url)
    session_factory = create_async_session_factory(engine)
    source_id = new_entity_id()
    now = datetime.now(UTC)
    detail_url = "https://www.grants.gov/search-results-detail/integration-assertion"
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id="grants-gov-api-v1",
        original_url=detail_url,
        retrieved_at=now,
    )
    item = SourceItem.create(
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="integration-assertion",
            canonical_url=detail_url,
        ),
        provenance=provenance,
        content_fingerprint="a" * 64,
        title="Assertion integration opportunity",
        snippet='{"cost_sharing":false}',
        content_type="application/json",
    )

    try:
        async with session_factory() as session, session.begin():
            await SqlAlchemySourceItemRepository(session).add_initial(item)

        explicit = make_assertion(
            item,
            field_path="funding.cost_sharing",
            value=False,
        )
        amount = make_assertion(
            item,
            field_path="funding.award_ceiling",
            value=Decimal("12500.50"),
        )
        deadline = make_assertion(
            item,
            field_path="application.deadline",
            value=date(2027, 1, 15),
        )
        captured_at = make_assertion(
            item,
            field_path="source.captured_at",
            value=now,
        )
        count = make_assertion(
            item,
            field_path="opportunity.identifier_count",
            value=42,
        )
        categories = make_assertion(
            item,
            field_path="funding.categories",
            value=("Energy", "Research"),
        )
        inferred = make_assertion(
            item,
            field_path="application.deadline_year",
            value=2027,
            status=AssertionStatus.INFERRED,
            inference_rule="year_component_of_explicit_deadline",
        )
        conflicting_first = make_assertion(
            item,
            field_path="organizer.name",
            value="Agency A",
        )
        conflicting_second = make_assertion(
            item,
            field_path="organizer.name",
            value="Agency B",
        )
        assessments = tuple(
            sorted(
                (
                    FieldAssertionAssessment(
                        field_path="funding.cost_sharing",
                        status=AssertionStatus.EXPLICIT,
                        assertions=(explicit,),
                    ),
                    FieldAssertionAssessment(
                        field_path="funding.award_ceiling",
                        status=AssertionStatus.EXPLICIT,
                        assertions=(amount,),
                    ),
                    FieldAssertionAssessment(
                        field_path="application.deadline",
                        status=AssertionStatus.EXPLICIT,
                        assertions=(deadline,),
                    ),
                    FieldAssertionAssessment(
                        field_path="source.captured_at",
                        status=AssertionStatus.EXPLICIT,
                        assertions=(captured_at,),
                    ),
                    FieldAssertionAssessment(
                        field_path="opportunity.identifier_count",
                        status=AssertionStatus.EXPLICIT,
                        assertions=(count,),
                    ),
                    FieldAssertionAssessment(
                        field_path="funding.categories",
                        status=AssertionStatus.EXPLICIT,
                        assertions=(categories,),
                    ),
                    FieldAssertionAssessment(
                        field_path="application.deadline_year",
                        status=AssertionStatus.INFERRED,
                        assertions=(inferred,),
                    ),
                    FieldAssertionAssessment(
                        field_path="organizer.name",
                        status=AssertionStatus.CONFLICTING,
                        assertions=(conflicting_first, conflicting_second),
                    ),
                    FieldAssertionAssessment(
                        field_path="funding.award_floor",
                        status=AssertionStatus.MISSING,
                        reason="not_present_in_provider_metadata",
                    ),
                ),
                key=lambda assessment: assessment.field_path,
            )
        )

        async with session_factory() as session, session.begin():
            repository = SqlAlchemySourceAssertionRepository(session)
            assert await repository.add_assessments(
                source_item_id=item.source_item_id,
                source_item_version=item.version,
                analyzer_version=ANALYZER,
                prompt_version=PROMPT,
                schema_version=SCHEMA,
                assessed_at=now,
                assessments=assessments,
            )

        async with session_factory() as session, session.begin():
            event_count = await session.scalar(
                select(func.count())
                .select_from(MatchResolutionEvidenceChangeModel)
                .where(
                    MatchResolutionEvidenceChangeModel.source_item_id == item.source_item_id,
                    MatchResolutionEvidenceChangeModel.source_item_version == item.version,
                    MatchResolutionEvidenceChangeModel.analyzer_version == ANALYZER,
                    MatchResolutionEvidenceChangeModel.prompt_version == PROMPT,
                    MatchResolutionEvidenceChangeModel.schema_version == SCHEMA,
                    MatchResolutionEvidenceChangeModel.processed_at.is_(None),
                )
            )
            assert event_count == 1

        async with session_factory() as session, session.begin():
            repository = SqlAlchemySourceAssertionRepository(session)
            stored = await repository.list_assessments(
                source_item_id=item.source_item_id,
                source_item_version=item.version,
                analyzer_version=ANALYZER,
                prompt_version=PROMPT,
                schema_version=SCHEMA,
            )
            assert stored == assessments
            referenced_assertions = tuple(
                assertion for assessment in assessments for assertion in assessment.assertions
            )
            requested_ids = tuple(item.assertion_id for item in reversed(referenced_assertions))
            traced_assertions = await repository.list_assertions_by_ids(requested_ids)
            assert traced_assertions == tuple(reversed(referenced_assertions))
            assert await repository.list_assertions_by_ids(()) == ()
            versioned_assessments = await repository.list_field_assessments_by_assertion_ids(
                requested_ids
            )
            assert tuple(item.assessment for item in versioned_assessments) == assessments
            assert all(
                record.source_item_id == item.source_item_id
                and record.source_item_version == item.version
                for record in versioned_assessments
            )
            conflicting = next(
                item.assessment
                for item in versioned_assessments
                if item.assessment.field_path == "organizer.name"
            )
            assert conflicting.status is AssertionStatus.CONFLICTING
            assert len(conflicting.assertions) == 2
            missing = next(
                item.assessment
                for item in versioned_assessments
                if item.assessment.field_path == "funding.award_floor"
            )
            assert missing.status is AssertionStatus.MISSING
            assert missing.reason == "not_present_in_provider_metadata"
            assert missing.assertions == ()
            assert await repository.list_field_assessments_by_assertion_ids(()) == ()
            retried_at = now + timedelta(seconds=30)
            retried_assessments = tuple(
                replace(
                    assessment,
                    assertions=tuple(
                        replace(
                            assertion,
                            assertion_id=new_entity_id(),
                            evidence=tuple(
                                replace(
                                    evidence,
                                    evidence_id=new_entity_id(),
                                    captured_at=retried_at,
                                )
                                for evidence in assertion.evidence
                            ),
                            extracted_at=retried_at,
                        )
                        for assertion in assessment.assertions
                    ),
                )
                for assessment in assessments
            )
            assert not await repository.add_assessments(
                source_item_id=item.source_item_id,
                source_item_version=item.version,
                analyzer_version=ANALYZER,
                prompt_version=PROMPT,
                schema_version=SCHEMA,
                assessed_at=retried_at,
                assessments=retried_assessments,
            )

        async with session_factory() as session, session.begin():
            event_count = await session.scalar(
                select(func.count())
                .select_from(MatchResolutionEvidenceChangeModel)
                .where(
                    MatchResolutionEvidenceChangeModel.source_item_id == item.source_item_id,
                    MatchResolutionEvidenceChangeModel.source_item_version == item.version,
                )
            )
            assert event_count == 1

        changed_amount = make_assertion(
            item,
            field_path="funding.award_ceiling",
            value=Decimal("12500.51"),
        )
        changed_batch = tuple(
            FieldAssertionAssessment(
                field_path=assessment.field_path,
                status=assessment.status,
                assertions=(
                    (changed_amount,)
                    if assessment.field_path == "funding.award_ceiling"
                    else assessment.assertions
                ),
                reason=assessment.reason,
            )
            for assessment in assessments
        )
        with pytest.raises(PersistenceMappingError, match="different results"):
            async with session_factory() as session, session.begin():
                await SqlAlchemySourceAssertionRepository(session).add_assessments(
                    source_item_id=item.source_item_id,
                    source_item_version=item.version,
                    analyzer_version=ANALYZER,
                    prompt_version=PROMPT,
                    schema_version=SCHEMA,
                    assessed_at=now,
                    assessments=changed_batch,
                )

        incomplete_batch = assessments[:-1]
        with pytest.raises(PersistenceMappingError, match="complete field set"):
            async with session_factory() as session, session.begin():
                await SqlAlchemySourceAssertionRepository(session).add_assessments(
                    source_item_id=item.source_item_id,
                    source_item_version=item.version,
                    analyzer_version=ANALYZER,
                    prompt_version=PROMPT,
                    schema_version=SCHEMA,
                    assessed_at=now,
                    assessments=incomplete_batch,
                )
    finally:
        # This test targets a dedicated *_test database. The source identity and its
        # current-version pointer form a restrictive FK cycle, so truncate the source
        # publication graph together instead of deleting either side first.
        async with engine.begin() as connection:
            await connection.execute(text("TRUNCATE TABLE source_items CASCADE"))
        await engine.dispose()
