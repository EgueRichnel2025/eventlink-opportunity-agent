"""Governance-before-network tests for Akin official-page inspection."""

from types import SimpleNamespace
from uuid import UUID

import pytest

from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.use_cases.official_opportunity_verification import (
    InspectOfficialPageForAkin,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    UsageDenialReason,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceOperation,
)

SOURCE_ID = EntityId(UUID("00000000-0000-7000-8000-000000000202"))


class FakeUsageEvaluator:
    def __init__(self, *, deny_operation: SourceOperation | None = None) -> None:
        self.operations: list[object] = []
        self.deny_operation = deny_operation

    async def execute(self, command):
        self.operations.append(command)
        allowed = command.operation is not self.deny_operation
        return SimpleNamespace(
            decision=SimpleNamespace(
                allowed=allowed,
                denial_reason=(UsageDenialReason.GOVERNANCE_NOT_APPROVED if not allowed else None),
            )
        )


class FakePageFetcher:
    def __init__(self) -> None:
        self.fetch_calls: list[str] = []

    @staticmethod
    def validate_url(value: str) -> str:
        return value.strip()

    async def fetch(self, url: str):
        self.fetch_calls.append(url)
        return SimpleNamespace(final_url=url, title="Opportunity")


class FakeFactExtractor:
    def extract(self, page):
        return ("extracted-fact",)


class FakeOperationalStatusRecorder:
    def __init__(self) -> None:
        self.commands: list[object] = []

    async def execute(self, command):
        self.commands.append(command)
        return SimpleNamespace(state=SimpleNamespace(status=command.operational_status))


@pytest.mark.asyncio
async def test_inspection_checks_fetch_analyze_store_before_fetching_page() -> None:
    evaluator = FakeUsageEvaluator()
    fetcher = FakePageFetcher()
    status_recorder = FakeOperationalStatusRecorder()
    workflow = InspectOfficialPageForAkin(
        evaluate_source_usage=evaluator,
        record_operational_status=status_recorder,
        page_fetcher=fetcher,
        fact_extractor=FakeFactExtractor(),
    )

    page, assessments, reporting_allowed = await workflow.execute(
        source_id=SOURCE_ID,
        page_url="https://provider.example.test/opportunity",
    )

    assert page.final_url == "https://provider.example.test/opportunity"
    assert assessments == ("extracted-fact",)
    assert reporting_allowed is True
    assert [item.operation for item in evaluator.operations] == [
        SourceOperation.FETCH_DETAILS,
        SourceOperation.ANALYZE_CONTENT,
        SourceOperation.STORE_CONTENT,
        SourceOperation.REDISTRIBUTE_CONTENT,
    ]
    assert all(item.destination_host == "provider.example.test" for item in evaluator.operations)
    assert [item.is_health_probe for item in evaluator.operations] == [True, False, False, False]
    assert len(status_recorder.commands) == 1
    assert status_recorder.commands[0].operational_status.value == "ENABLED"
    assert all(
        item.purpose == "opportunity_official_provider_verification"
        for item in evaluator.operations
    )
    assert fetcher.fetch_calls == ["https://provider.example.test/opportunity"]


@pytest.mark.asyncio
async def test_inspection_does_not_fetch_when_any_required_scope_is_denied() -> None:
    evaluator = FakeUsageEvaluator(deny_operation=SourceOperation.ANALYZE_CONTENT)
    fetcher = FakePageFetcher()
    status_recorder = FakeOperationalStatusRecorder()
    workflow = InspectOfficialPageForAkin(
        evaluate_source_usage=evaluator,
        record_operational_status=status_recorder,
        page_fetcher=fetcher,
        fact_extractor=FakeFactExtractor(),
    )

    with pytest.raises(SourceUsageDenied):
        await workflow.execute(
            source_id=SOURCE_ID,
            page_url="https://provider.example.test/opportunity",
        )

    assert [item.operation for item in evaluator.operations] == [
        SourceOperation.FETCH_DETAILS,
        SourceOperation.ANALYZE_CONTENT,
    ]
    assert fetcher.fetch_calls == []
    assert status_recorder.commands == []


@pytest.mark.asyncio
async def test_inspection_can_complete_internally_without_permission_to_report_facts() -> None:
    evaluator = FakeUsageEvaluator(deny_operation=SourceOperation.REDISTRIBUTE_CONTENT)
    fetcher = FakePageFetcher()
    status_recorder = FakeOperationalStatusRecorder()
    workflow = InspectOfficialPageForAkin(
        evaluate_source_usage=evaluator,
        record_operational_status=status_recorder,
        page_fetcher=fetcher,
        fact_extractor=FakeFactExtractor(),
    )

    page, assessments, reporting_allowed = await workflow.execute(
        source_id=SOURCE_ID,
        page_url="https://provider.example.test/opportunity",
    )

    assert page.final_url == "https://provider.example.test/opportunity"
    assert assessments == ("extracted-fact",)
    assert reporting_allowed is False
    assert evaluator.operations[-1].operation is SourceOperation.REDISTRIBUTE_CONTENT
    assert fetcher.fetch_calls == ["https://provider.example.test/opportunity"]
    assert len(status_recorder.commands) == 1
