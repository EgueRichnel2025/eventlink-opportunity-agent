"""Tests for governed assertion extraction orchestration."""

from datetime import UTC, datetime
from types import SimpleNamespace, TracebackType
from unittest.mock import AsyncMock, Mock

import pytest

from opportunity_agent.application.contracts.commands.extract_source_item_assertions import (
    ExtractSourceItemAssertionsCommand,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.use_cases.source_item_extraction import (
    ExtractSourceItemAssertions,
)
from opportunity_agent.domain.assertions import AssertionStatus, FieldAssertionAssessment
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    UsageDecision,
    UsageDenialReason,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
    SourceOperation,
)
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance

NOW = datetime(2026, 12, 23, 8, 0, tzinfo=UTC)


def make_source_item() -> SourceItem:
    source_id = new_entity_id()
    url = "https://www.grants.gov/search-results-detail/unit-extraction"
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id="grants-gov-api-v1",
        original_url=url,
        retrieved_at=NOW,
    )
    return SourceItem.create(
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="unit-extraction",
            canonical_url=url,
        ),
        provenance=provenance,
        content_fingerprint="e" * 64,
        title="A source-backed opportunity",
        snippet='{"close_date":"01/15/2027"}',
        content_type="application/json",
    )


class FakeExtractor:
    analyzer_version = "extractor-v1"
    prompt_version = "deterministic-v1"
    schema_version = "assertions-v1"

    def __init__(self, assessments: tuple[FieldAssertionAssessment, ...]) -> None:
        self.assessments = assessments
        self.called_with: tuple[SourceItem, datetime | None] | None = None

    def extract(
        self,
        source_item: SourceItem,
        *,
        extracted_at: datetime | None = None,
    ) -> tuple[FieldAssertionAssessment, ...]:
        self.called_with = (source_item, extracted_at)
        return self.assessments


class FakeAssertionRepository:
    def __init__(self, *, persisted: bool = True) -> None:
        self.persisted = persisted
        self.received: dict[str, object] | None = None
        self.assessments: tuple[FieldAssertionAssessment, ...] = ()

    async def add_assessments(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
        assessed_at: datetime,
        assessments: tuple[FieldAssertionAssessment, ...],
    ) -> bool:
        self.received = {
            "source_item_id": source_item_id,
            "source_item_version": source_item_version,
            "analyzer_version": analyzer_version,
            "prompt_version": prompt_version,
            "schema_version": schema_version,
            "assessed_at": assessed_at,
            "assessments": assessments,
        }
        self.assessments = assessments
        return self.persisted

    async def list_assessments(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
    ) -> tuple[FieldAssertionAssessment, ...]:
        return self.assessments


class FakeUnitOfWork:
    def __init__(self, repository: FakeAssertionRepository) -> None:
        self.source_assertions = repository
        self.commit = AsyncMock()
        self.entered = False

    async def __aenter__(self) -> FakeUnitOfWork:
        self.entered = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None


def make_assessments() -> tuple[FieldAssertionAssessment, ...]:
    return (
        FieldAssertionAssessment(
            field_path="funding.award_floor",
            status=AssertionStatus.MISSING,
            reason="provider_field_not_present",
        ),
    )


@pytest.mark.asyncio
async def test_extracts_only_after_approved_analyze_content_and_persists_batch() -> None:
    item = make_source_item()
    assessments = make_assessments()
    extractor = FakeExtractor(assessments)
    usage = Mock()
    usage.execute = AsyncMock(return_value=SimpleNamespace(decision=UsageDecision(True)))
    repository = FakeAssertionRepository()
    unit_of_work = FakeUnitOfWork(repository)
    command = ExtractSourceItemAssertionsCommand(
        source_item=item,
        access_method=SourceAccessMethod.OFFICIAL_API,
        content_type="application/json",
        purpose="opportunity_discovery",
        extracted_at=NOW,
    )

    result = await ExtractSourceItemAssertions(
        extractor,
        usage,
        unit_of_work,
    ).execute(command)

    usage_command = usage.execute.await_args.args[0]
    assert usage_command.source_id == item.identity.source_id
    assert usage_command.access_method is SourceAccessMethod.OFFICIAL_API
    assert usage_command.operation is SourceOperation.ANALYZE_CONTENT
    assert usage_command.content_type == "application/json"
    assert usage_command.purpose == "opportunity_discovery"
    assert extractor.called_with == (item, NOW)
    assert repository.received is not None
    assert repository.received["source_item_id"] == item.source_item_id
    assert repository.received["source_item_version"] == item.version
    assert repository.received["analyzer_version"] == "extractor-v1"
    assert repository.received["prompt_version"] == "deterministic-v1"
    assert repository.received["schema_version"] == "assertions-v1"
    assert repository.received["assessed_at"] == NOW
    assert repository.received["assessments"] == assessments
    assert unit_of_work.entered
    unit_of_work.commit.assert_awaited_once()
    assert result.assessments == assessments
    assert result.persisted is True
    assert result.analyzer_version == "extractor-v1"


@pytest.mark.asyncio
async def test_governance_denial_prevents_extraction_and_persistence() -> None:
    item = make_source_item()
    extractor = FakeExtractor(make_assessments())
    usage = Mock()
    usage.execute = AsyncMock(
        return_value=SimpleNamespace(
            decision=UsageDecision(False, UsageDenialReason.OPERATION_OUTSIDE_SCOPE)
        )
    )
    repository = FakeAssertionRepository()
    unit_of_work = FakeUnitOfWork(repository)

    with pytest.raises(SourceUsageDenied):
        await ExtractSourceItemAssertions(
            extractor,
            usage,
            unit_of_work,
        ).execute(
            ExtractSourceItemAssertionsCommand(
                source_item=item,
                access_method=SourceAccessMethod.OFFICIAL_API,
                content_type="application/json",
                purpose="opportunity_discovery",
            )
        )

    assert extractor.called_with is None
    assert not unit_of_work.entered
    assert repository.received is None
    unit_of_work.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_persisted_flag_is_false_for_idempotent_retries() -> None:
    item = make_source_item()
    assessments = make_assessments()
    extractor = FakeExtractor(assessments)
    usage = Mock()
    usage.execute = AsyncMock(return_value=SimpleNamespace(decision=UsageDecision(True)))
    repository = FakeAssertionRepository(persisted=False)
    unit_of_work = FakeUnitOfWork(repository)

    result = await ExtractSourceItemAssertions(extractor, usage, unit_of_work).execute(
        ExtractSourceItemAssertionsCommand(
            source_item=item,
            access_method=SourceAccessMethod.OFFICIAL_API,
            content_type="application/json",
            purpose="opportunity_discovery",
        )
    )

    assert result.persisted is False
    unit_of_work.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_naive_extraction_time_is_rejected_before_governance_or_extraction() -> None:
    item = make_source_item()
    extractor = FakeExtractor(make_assessments())
    usage = Mock()
    usage.execute = AsyncMock()
    repository = FakeAssertionRepository()
    unit_of_work = FakeUnitOfWork(repository)

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        await ExtractSourceItemAssertions(extractor, usage, unit_of_work).execute(
            ExtractSourceItemAssertionsCommand(
                source_item=item,
                access_method=SourceAccessMethod.OFFICIAL_API,
                content_type="application/json",
                purpose="opportunity_discovery",
                extracted_at=datetime(2026, 12, 23, 8, 0),
            )
        )

    usage.execute.assert_not_awaited()
    assert extractor.called_with is None
    assert not unit_of_work.entered
