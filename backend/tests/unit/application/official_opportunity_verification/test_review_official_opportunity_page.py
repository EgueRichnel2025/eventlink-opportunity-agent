"""Tests for governance-gated official-provider page review orchestration."""

from datetime import UTC, datetime
from types import SimpleNamespace, TracebackType
from unittest.mock import AsyncMock

import pytest

from opportunity_agent.application.contracts.commands.review_official_opportunity_page import (
    ReviewOfficialOpportunityPageCommand,
)
from opportunity_agent.application.contracts.results.source_usage_results import (
    EvaluateSourceUsageResult,
)
from opportunity_agent.application.contracts.security.authenticated_actor import AuthenticatedActor
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernancePermissionDenied,
    SourceUsageDenied,
)
from opportunity_agent.application.security.project_owner_authorizer import (
    ProjectOwnerSourceGovernanceAuthorizer,
)
from opportunity_agent.application.use_cases.official_opportunity_verification import (
    ReviewOfficialOpportunityPage,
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
from opportunity_agent.integrations.official_opportunity_fact_extractor import (
    OfficialOpportunityFactExtractor,
)
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
    OfficialPageSnapshot,
)

AT = datetime(2026, 12, 24, 0, 0, tzinfo=UTC)


def actor() -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer="https://identity.example.test",
        subject="project-owner-01",
        authenticated_at=AT,
        authentication_method="test-verifier",
    )


class FakeAuthorizer:
    def __init__(self, *, allowed: bool = True) -> None:
        self.allowed = allowed
        self.calls = []

    def require_permission(self, actor_value, permission) -> None:
        self.calls.append((actor_value, permission))
        if not self.allowed:
            raise SourceGovernancePermissionDenied(
                permission=permission,
                reason="ACTOR_IS_NOT_PROJECT_OWNER",
            )


def command(**overrides) -> ReviewOfficialOpportunityPageCommand:
    values = {
        "actor": actor(),
        "official_source_id": new_entity_id(),
        "official_expected_hostname": "provider.example",
        "official_page_url": "https://provider.example/opportunity",
        "official_purpose": "opportunity_official_provider_verification",
        "rss_source_id": new_entity_id(),
        "rss_access_method": SourceAccessMethod.PUBLIC_FEED,
        "rss_content_type": "application/rss+xml",
        "rss_purpose": "opportunity_discovery",
        "source_item_id": new_entity_id(),
        "source_item_version": 1,
        "rss_analyzer_version": "rss-labelled-metadata-v1",
        "rss_prompt_version": "not_applicable_deterministic_extractor",
        "rss_schema_version": "rss-opportunity-assertions-v1",
    }
    values.update(overrides)
    return ReviewOfficialOpportunityPageCommand(**values)


def snapshot() -> OfficialPageSnapshot:
    return OfficialPageSnapshot(
        requested_url="https://provider.example/opportunity",
        final_url="https://provider.example/opportunity",
        status_code=200,
        content_type="text/html",
        fetched_at=AT,
        title="Research Fellowship",
        description=None,
        visible_text="Application deadline: 15 March 2027.",
        links=(),
        bytes_received=128,
    )


def rss_assessments() -> tuple[FieldAssertionAssessment, ...]:
    return (
        FieldAssertionAssessment(
            field_path="application.deadline",
            status=AssertionStatus.MISSING,
            reason="not_explicitly_stated_in_feed_item",
        ),
    )


class FakeUsageEvaluator:
    def __init__(self, decisions: list[UsageDecision] | None = None) -> None:
        self.decisions = decisions or [UsageDecision(True)] * 4
        self.commands = []
        self.execute = AsyncMock(side_effect=self._execute)

    async def _execute(self, usage_command):
        self.commands.append(usage_command)
        return EvaluateSourceUsageResult(
            source_id=usage_command.source_id,
            decision=self.decisions[len(self.commands) - 1],
        )


class FakeAssertionRepository:
    def __init__(self, assessments=None) -> None:
        self.assessments = rss_assessments() if assessments is None else assessments
        self.request = None

    async def list_assessments(self, **kwargs):
        self.request = kwargs
        return self.assessments


class FakeUnitOfWork:
    def __init__(self, repository: FakeAssertionRepository) -> None:
        self.source_assertions = repository
        self.entered = False

    async def __aenter__(self):
        self.entered = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None


class FakeSourceItemRepository:
    def __init__(self, source_id, content_type: str) -> None:
        self.source_id = source_id
        self.content_type = content_type
        self.request = None

    async def get_version(self, source_item_id, version):
        self.request = (source_item_id, version)
        return SimpleNamespace(
            identity=SimpleNamespace(source_id=self.source_id),
            content_type=self.content_type,
        )


class FakeCatalogUnitOfWork:
    def __init__(self, source_id, content_type: str) -> None:
        self.source_items = FakeSourceItemRepository(source_id, content_type)
        self.entered = False

    async def __aenter__(self):
        self.entered = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None


class FakeOfficialPageReviewRepository:
    def __init__(self) -> None:
        self.review = None
        self.add = AsyncMock(side_effect=self._add)

    async def _add(self, review) -> None:
        self.review = review


class FakeOfficialPageReviewUnitOfWork:
    def __init__(self) -> None:
        self.official_page_reviews = FakeOfficialPageReviewRepository()
        self.commit = AsyncMock()
        self.entered = False

    async def __aenter__(self):
        self.entered = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None


class FakeFactExtractor:
    analyzer_version = "official-provider-labelled-facts-v1"

    def extract(self, page_value):
        return OfficialOpportunityFactExtractor().extract(page_value)


class FakePageFetcher:
    validate_url = staticmethod(OfficialOpportunityPageFetcher.validate_url)

    def __init__(self) -> None:
        self.fetch = AsyncMock(return_value=snapshot())


@pytest.mark.asyncio
async def test_approved_sources_allow_fetch_only_after_four_exact_preflights() -> None:
    request = command()
    usage = FakeUsageEvaluator()
    repository = FakeAssertionRepository()
    unit_of_work = FakeUnitOfWork(repository)
    fetcher = FakePageFetcher()
    catalog = FakeCatalogUnitOfWork(request.rss_source_id, request.rss_content_type)
    review_uow = FakeOfficialPageReviewUnitOfWork()

    authorizer = FakeAuthorizer()
    result = await ReviewOfficialOpportunityPage(
        evaluate_source_usage=usage,
        authorizer=authorizer,
        catalog_unit_of_work=catalog,
        source_assertion_unit_of_work=unit_of_work,
        official_page_review_unit_of_work=review_uow,
        page_fetcher=fetcher,
        fact_extractor=FakeFactExtractor(),
    ).execute(request)

    assert authorizer.calls == [
        (request.actor, SourceGovernancePermission.REVIEW_OFFICIAL_OPPORTUNITY_PAGE)
    ]
    assert len(usage.commands) == 4
    assert [item.operation for item in usage.commands] == [
        SourceOperation.FETCH_DETAILS,
        SourceOperation.ANALYZE_CONTENT,
        SourceOperation.STORE_CONTENT,
        SourceOperation.ANALYZE_CONTENT,
    ]
    assert usage.commands[0].source_id == request.official_source_id
    assert usage.commands[1].source_id == request.official_source_id
    assert usage.commands[2].source_id == request.official_source_id
    assert usage.commands[3].source_id == request.rss_source_id
    assert usage.commands[0].access_method is SourceAccessMethod.PUBLIC_WEB_PAGE
    assert usage.commands[0].content_type == "text/html"
    assert usage.commands[2].operation is SourceOperation.STORE_CONTENT
    assert usage.commands[2].access_method is SourceAccessMethod.PUBLIC_WEB_PAGE
    assert usage.commands[2].content_type == "text/html"
    assert usage.commands[3].access_method is SourceAccessMethod.PUBLIC_FEED
    assert usage.commands[3].content_type == "application/rss+xml"
    assert usage.commands[3].purpose == "opportunity_discovery"
    assert catalog.source_items.request == (request.source_item_id, request.source_item_version)
    assert repository.request["source_item_id"] == request.source_item_id
    assert repository.request["source_item_version"] == request.source_item_version
    fetcher.fetch.assert_awaited_once_with(request.official_page_url)
    assert result.page == snapshot()
    assert result.rss_assessments == rss_assessments()
    assert result.comparisons
    assert result.persisted is True
    assert review_uow.entered is True
    assert review_uow.commit.await_count == 1
    assert review_uow.official_page_reviews.review is result.review
    assert result.review.expected_hostname == "provider.example"
    assert not hasattr(result.review, "visible_text")


@pytest.mark.asyncio
@pytest.mark.parametrize("denied_index", [0, 1, 2, 3])
async def test_any_missing_approval_prevents_network_request(denied_index: int) -> None:
    decisions = [UsageDecision(True)] * 4
    decisions[denied_index] = UsageDecision(False, UsageDenialReason.GOVERNANCE_NOT_APPROVED)
    usage = FakeUsageEvaluator(decisions)
    fetcher = FakePageFetcher()
    review_uow = FakeOfficialPageReviewUnitOfWork()
    request = command()

    with pytest.raises(SourceUsageDenied):
        await ReviewOfficialOpportunityPage(
            evaluate_source_usage=usage,
            authorizer=FakeAuthorizer(),
            catalog_unit_of_work=FakeCatalogUnitOfWork(
                request.rss_source_id, request.rss_content_type
            ),
            source_assertion_unit_of_work=FakeUnitOfWork(FakeAssertionRepository()),
            official_page_review_unit_of_work=review_uow,
            page_fetcher=fetcher,
            fact_extractor=FakeFactExtractor(),
        ).execute(request)

    fetcher.fetch.assert_not_awaited()
    assert review_uow.entered is False
    assert len(usage.commands) == denied_index + 1


@pytest.mark.asyncio
async def test_unregistered_or_unextracted_rss_item_prevents_fetch() -> None:
    request = command()
    usage = FakeUsageEvaluator()
    fetcher = FakePageFetcher()
    repository = FakeAssertionRepository(assessments=())

    with pytest.raises(ApplicationResourceNotFound, match="RSS assertion batch"):
        await ReviewOfficialOpportunityPage(
            evaluate_source_usage=usage,
            authorizer=FakeAuthorizer(),
            catalog_unit_of_work=FakeCatalogUnitOfWork(
                request.rss_source_id, request.rss_content_type
            ),
            source_assertion_unit_of_work=FakeUnitOfWork(repository),
            official_page_review_unit_of_work=FakeOfficialPageReviewUnitOfWork(),
            page_fetcher=fetcher,
            fact_extractor=FakeFactExtractor(),
        ).execute(request)

    fetcher.fetch.assert_not_awaited()


@pytest.mark.asyncio
async def test_candidate_url_must_match_configured_provider_hostname() -> None:
    request = command(official_page_url="https://lookalike.example/opportunity")
    usage = FakeUsageEvaluator()
    fetcher = FakePageFetcher()

    with pytest.raises(InvalidValueObject, match="hostname"):
        await ReviewOfficialOpportunityPage(
            evaluate_source_usage=usage,
            authorizer=FakeAuthorizer(),
            catalog_unit_of_work=FakeCatalogUnitOfWork(
                request.rss_source_id, request.rss_content_type
            ),
            source_assertion_unit_of_work=FakeUnitOfWork(FakeAssertionRepository()),
            official_page_review_unit_of_work=FakeOfficialPageReviewUnitOfWork(),
            page_fetcher=fetcher,
            fact_extractor=FakeFactExtractor(),
        ).execute(request)

    usage.execute.assert_not_awaited()
    fetcher.fetch.assert_not_awaited()


@pytest.mark.asyncio
async def test_same_source_identity_cannot_be_used_as_rss_and_provider() -> None:
    source_id: EntityId = new_entity_id()
    request = command(rss_source_id=source_id, official_source_id=source_id)
    usage = FakeUsageEvaluator()
    fetcher = FakePageFetcher()

    with pytest.raises(InvalidValueObject, match="distinct sources"):
        await ReviewOfficialOpportunityPage(
            evaluate_source_usage=usage,
            authorizer=FakeAuthorizer(),
            catalog_unit_of_work=FakeCatalogUnitOfWork(
                request.rss_source_id, request.rss_content_type
            ),
            source_assertion_unit_of_work=FakeUnitOfWork(FakeAssertionRepository()),
            official_page_review_unit_of_work=FakeOfficialPageReviewUnitOfWork(),
            page_fetcher=fetcher,
            fact_extractor=FakeFactExtractor(),
        ).execute(request)

    usage.execute.assert_not_awaited()
    fetcher.fetch.assert_not_awaited()


@pytest.mark.asyncio
async def test_persisted_rss_item_must_belong_to_authorized_source() -> None:
    request = command()
    usage = FakeUsageEvaluator()
    fetcher = FakePageFetcher()
    catalog = FakeCatalogUnitOfWork(new_entity_id(), request.rss_content_type)

    with pytest.raises(InvalidValueObject, match="does not own"):
        await ReviewOfficialOpportunityPage(
            evaluate_source_usage=usage,
            authorizer=FakeAuthorizer(),
            catalog_unit_of_work=catalog,
            source_assertion_unit_of_work=FakeUnitOfWork(FakeAssertionRepository()),
            official_page_review_unit_of_work=FakeOfficialPageReviewUnitOfWork(),
            page_fetcher=fetcher,
            fact_extractor=FakeFactExtractor(),
        ).execute(request)

    assert catalog.source_items.request == (request.source_item_id, request.source_item_version)
    fetcher.fetch.assert_not_awaited()


@pytest.mark.asyncio
async def test_persisted_rss_content_type_must_match_authorized_media_type() -> None:
    request = command()
    usage = FakeUsageEvaluator()
    fetcher = FakePageFetcher()

    with pytest.raises(InvalidValueObject, match="content type"):
        await ReviewOfficialOpportunityPage(
            evaluate_source_usage=usage,
            authorizer=FakeAuthorizer(),
            catalog_unit_of_work=FakeCatalogUnitOfWork(request.rss_source_id, "text/html"),
            source_assertion_unit_of_work=FakeUnitOfWork(FakeAssertionRepository()),
            official_page_review_unit_of_work=FakeOfficialPageReviewUnitOfWork(),
            page_fetcher=fetcher,
            fact_extractor=FakeFactExtractor(),
        ).execute(request)

    fetcher.fetch.assert_not_awaited()


@pytest.mark.asyncio
async def test_non_owner_is_denied_before_any_source_usage_or_network_access() -> None:
    request = command(
        actor=AuthenticatedActor(
            issuer="https://identity.example.test",
            subject="ordinary-user-99",
            authenticated_at=AT,
            authentication_method="test-verifier",
        )
    )
    usage = FakeUsageEvaluator()
    fetcher = FakePageFetcher()
    authorizer = ProjectOwnerSourceGovernanceAuthorizer(
        owner_issuer="https://identity.example.test",
        owner_subject="project-owner-01",
    )

    with pytest.raises(SourceGovernancePermissionDenied):
        await ReviewOfficialOpportunityPage(
            evaluate_source_usage=usage,
            authorizer=authorizer,
            catalog_unit_of_work=FakeCatalogUnitOfWork(
                request.rss_source_id, request.rss_content_type
            ),
            source_assertion_unit_of_work=FakeUnitOfWork(FakeAssertionRepository()),
            official_page_review_unit_of_work=FakeOfficialPageReviewUnitOfWork(),
            page_fetcher=fetcher,
            fact_extractor=FakeFactExtractor(),
        ).execute(request)

    assert usage.execute.await_count == 0
    fetcher.fetch.assert_not_awaited()
    # The real project-owner policy rejects a verified but non-owner identity.
