"""Governance-before-I/O tests for transient Web search."""

from datetime import UTC, datetime
from uuid import UUID

import pytest

from opportunity_agent.application.contracts.web_search import (
    WebSearchHit,
    WebSearchRequest,
    WebSearchResponse,
)
from opportunity_agent.application.errors import SourceUsageDenied, WebSearchProviderFailure
from opportunity_agent.application.use_cases.search_web import SearchWeb
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    UsageDecision,
    UsageDenialReason,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)

SOURCE_ID = EntityId(UUID("01a29233-74a7-7608-9f93-3483853fa4d5"))
NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)


class FakeProvider:
    source_id = SOURCE_ID
    provider_id = "fake-search-v1"
    access_method = SourceAccessMethod.SEARCH_PROVIDER
    content_type = "application/json"

    def __init__(self) -> None:
        self.calls = 0
        self.failure: WebSearchProviderFailure | None = None

    async def search(self, request: WebSearchRequest) -> WebSearchResponse:
        self.calls += 1
        if self.failure is not None:
            raise self.failure
        return WebSearchResponse(
            source_id=SOURCE_ID,
            provider_id=self.provider_id,
            query=request.query,
            retrieved_at=NOW,
            results=(
                WebSearchHit(
                    title="Scholarship lead",
                    url="https://provider.example/scholarship",
                    content="A search lead, not a verified opportunity.",
                    score=0.9,
                ),
            ),
        )

    async def aclose(self) -> None:
        return None


class FakeRegistry:
    def __init__(self, provider: FakeProvider) -> None:
        self.provider = provider

    def get(self, source_id: EntityId) -> FakeProvider:
        assert source_id == SOURCE_ID
        return self.provider


class FakeEvaluator:
    def __init__(self, allowed: bool = True) -> None:
        self.allowed = allowed
        self.commands = []

    async def execute(self, command):
        self.commands.append(command)
        return type(
            "DecisionResult",
            (),
            {
                "decision": UsageDecision(
                    allowed=self.allowed,
                    denial_reason=(
                        None if self.allowed else UsageDenialReason.GOVERNANCE_NOT_APPROVED
                    ),
                )
            },
        )()


class FakeRecorder:
    def __init__(self) -> None:
        self.commands = []

    async def execute(self, command):
        self.commands.append(command)
        return None


def make_service(*, allowed: bool = True):
    provider = FakeProvider()
    evaluator = FakeEvaluator(allowed=allowed)
    recorder = FakeRecorder()
    service = SearchWeb(
        provider_registry=FakeRegistry(provider),
        evaluate_source_usage=evaluator,
        record_operational_status=recorder,
    )
    return service, provider, evaluator, recorder


@pytest.mark.asyncio
async def test_search_checks_governance_before_provider_and_returns_transient_results() -> None:
    service, provider, evaluator, recorder = make_service()
    result = await service.execute(
        source_id=SOURCE_ID,
        request=WebSearchRequest(query="AI scholarships in Benin"),
    )

    assert provider.calls == 1
    assert len(evaluator.commands) == 1
    assert evaluator.commands[0].access_method is SourceAccessMethod.SEARCH_PROVIDER
    assert evaluator.commands[0].operation is SourceOperation.DISCOVER
    assert evaluator.commands[0].content_type == "application/json"
    assert evaluator.commands[0].purpose == "opportunity_discovery"
    assert evaluator.commands[0].is_health_probe is True
    assert result.results[0].title == "Scholarship lead"
    assert len(recorder.commands) == 1
    assert recorder.commands[0].operational_status is OperationalStatus.ENABLED


@pytest.mark.asyncio
async def test_unauthorized_source_is_rejected_before_provider_io() -> None:
    service, provider, evaluator, recorder = make_service(allowed=False)
    with pytest.raises(SourceUsageDenied):
        await service.execute(
            source_id=SOURCE_ID,
            request=WebSearchRequest(query="AI scholarships"),
        )
    assert len(evaluator.commands) == 1
    assert provider.calls == 0
    assert recorder.commands == []


@pytest.mark.asyncio
async def test_provider_failure_updates_operational_state_and_reraises() -> None:
    service, provider, _, recorder = make_service()
    provider.failure = WebSearchProviderFailure(
        code="TAVILY_RATE_LIMITED",
        operational_status=OperationalStatus.RATE_LIMITED,
    )
    with pytest.raises(WebSearchProviderFailure, match="could not be completed"):
        await service.execute(
            source_id=SOURCE_ID,
            request=WebSearchRequest(query="AI scholarships"),
        )
    assert provider.calls == 1
    assert recorder.commands[0].operational_status is OperationalStatus.RATE_LIMITED
    assert "TAVILY_RATE_LIMITED" in recorder.commands[0].change_reason
