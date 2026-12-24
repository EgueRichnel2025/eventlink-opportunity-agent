"""Run an official-provider page review only after both sources pass governance."""

from datetime import UTC, datetime
from urllib.parse import urlsplit

from opportunity_agent.application.contracts.commands.evaluate_source_usage import (
    EvaluateSourceUsageCommand,
)
from opportunity_agent.application.contracts.commands.review_official_opportunity_page import (
    ReviewOfficialOpportunityPageCommand,
)
from opportunity_agent.application.contracts.results import ReviewOfficialOpportunityPageResult
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound, SourceUsageDenied
from opportunity_agent.application.ports.official_opportunity_fact_extractor import (
    OfficialOpportunityFactExtractorPort,
)
from opportunity_agent.application.ports.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcherPort,
)
from opportunity_agent.application.ports.security.source_governance_authorizer import (
    SourceGovernanceAuthorizer,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.application.ports.transactions.official_page_review_unit_of_work import (
    OfficialPageReviewUnitOfWork,
)
from opportunity_agent.application.ports.transactions.source_assertion_unit_of_work import (
    SourceAssertionUnitOfWork,
)
from opportunity_agent.application.use_cases.source_governance.evaluate_source_usage import (
    EvaluateSourceUsage,
)
from opportunity_agent.domain.official_verification.entities import OfficialOpportunityPageReview
from opportunity_agent.domain.official_verification.services import compare_official_page_facts
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
    SourceOperation,
)

_PROVIDER_CONTENT_TYPE = "text/html"


class ReviewOfficialOpportunityPage:
    """Fetch and compare one provider page under exact, independent source permissions.

    The provider's source identity and expected hostname must come from trusted
    application configuration. The workflow never follows redirects or persists HTML.
    """

    def __init__(
        self,
        *,
        evaluate_source_usage: EvaluateSourceUsage,
        authorizer: SourceGovernanceAuthorizer,
        catalog_unit_of_work: CatalogUnitOfWork,
        source_assertion_unit_of_work: SourceAssertionUnitOfWork,
        official_page_review_unit_of_work: OfficialPageReviewUnitOfWork,
        page_fetcher: OfficialOpportunityPageFetcherPort,
        fact_extractor: OfficialOpportunityFactExtractorPort,
    ) -> None:
        self._evaluate_source_usage = evaluate_source_usage
        self._authorizer = authorizer
        self._catalog_unit_of_work = catalog_unit_of_work
        self._source_assertion_unit_of_work = source_assertion_unit_of_work
        self._official_page_review_unit_of_work = official_page_review_unit_of_work
        self._page_fetcher = page_fetcher
        self._fact_extractor = fact_extractor

    async def execute(
        self,
        command: ReviewOfficialOpportunityPageCommand,
    ) -> ReviewOfficialOpportunityPageResult:
        """Preflight all required scopes, load persisted RSS evidence, then make one GET."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.REVIEW_OFFICIAL_OPPORTUNITY_PAGE,
        )
        requested_url = self._page_fetcher.validate_url(command.official_page_url)
        expected_hostname = command.official_expected_hostname.strip().lower().rstrip(".")
        if (
            not expected_hostname
            or "/" in expected_hostname
            or ":" in expected_hostname
            or "*" in expected_hostname
        ):
            raise InvalidValueObject("Expected official provider hostname is invalid.")
        actual_hostname = urlsplit(requested_url).hostname
        if actual_hostname is None or actual_hostname.lower().rstrip(".") != expected_hostname:
            raise InvalidValueObject(
                "Official page URL does not match the configured provider hostname."
            )
        if command.official_source_id == command.rss_source_id:
            raise InvalidValueObject(
                "Official provider and RSS aggregator must be distinct sources."
            )
        if command.source_item_version < 1:
            raise InvalidValueObject("RSS source item version must be positive.")

        await self._require_allowed(
            source_id=command.official_source_id,
            access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
            operation=SourceOperation.FETCH_DETAILS,
            content_type=_PROVIDER_CONTENT_TYPE,
            purpose=command.official_purpose,
        )
        await self._require_allowed(
            source_id=command.official_source_id,
            access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
            operation=SourceOperation.ANALYZE_CONTENT,
            content_type=_PROVIDER_CONTENT_TYPE,
            purpose=command.official_purpose,
        )
        await self._require_allowed(
            source_id=command.official_source_id,
            access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
            operation=SourceOperation.STORE_CONTENT,
            content_type=_PROVIDER_CONTENT_TYPE,
            purpose=command.official_purpose,
        )
        await self._require_allowed(
            source_id=command.rss_source_id,
            access_method=command.rss_access_method,
            operation=SourceOperation.ANALYZE_CONTENT,
            content_type=command.rss_content_type,
            purpose=command.rss_purpose,
        )

        async with self._catalog_unit_of_work as transaction:
            source_item = await transaction.source_items.get_version(
                command.source_item_id,
                command.source_item_version,
            )
        if source_item is None:
            raise ApplicationResourceNotFound(
                "RSS source item version",
                f"{command.source_item_id}@{command.source_item_version}",
            )
        if source_item.identity.source_id != command.rss_source_id:
            raise InvalidValueObject(
                "RSS source identity does not own the requested source item version."
            )
        if source_item.content_type != command.rss_content_type:
            raise InvalidValueObject(
                "RSS content type does not match the persisted source item version."
            )

        async with self._source_assertion_unit_of_work as transaction:
            rss_assessments = await transaction.source_assertions.list_assessments(
                source_item_id=command.source_item_id,
                source_item_version=command.source_item_version,
                analyzer_version=command.rss_analyzer_version,
                prompt_version=command.rss_prompt_version,
                schema_version=command.rss_schema_version,
            )
        if not rss_assessments:
            raise ApplicationResourceNotFound(
                "RSS assertion batch",
                f"{command.source_item_id}@{command.source_item_version}",
            )

        page = await self._page_fetcher.fetch(requested_url)
        official_assessments = self._fact_extractor.extract(page)
        comparisons = compare_official_page_facts(rss_assessments, official_assessments)
        reviewed_at = datetime.now(UTC)
        review = OfficialOpportunityPageReview.create(
            official_source_id=command.official_source_id,
            rss_source_id=command.rss_source_id,
            source_item_id=command.source_item_id,
            source_item_version=command.source_item_version,
            requested_url=page.requested_url,
            expected_hostname=expected_hostname,
            final_url=page.final_url,
            fetched_at=page.fetched_at,
            reviewed_at=reviewed_at,
            http_status=page.status_code,
            content_type=page.content_type,
            bytes_received=page.bytes_received,
            official_analyzer_version=self._fact_extractor.analyzer_version,
            rss_analyzer_version=command.rss_analyzer_version,
            rss_prompt_version=command.rss_prompt_version,
            rss_schema_version=command.rss_schema_version,
            official_assessments=official_assessments,
            comparisons=comparisons,
        )
        async with self._official_page_review_unit_of_work as transaction:
            await transaction.official_page_reviews.add(review)
            await transaction.commit()
        return ReviewOfficialOpportunityPageResult(
            page=page,
            official_assessments=official_assessments,
            rss_assessments=rss_assessments,
            comparisons=comparisons,
            review=review,
            persisted=True,
        )

    async def _require_allowed(
        self,
        *,
        source_id: EntityId,
        access_method: SourceAccessMethod,
        operation: SourceOperation,
        content_type: str,
        purpose: str,
    ) -> None:
        result = await self._evaluate_source_usage.execute(
            EvaluateSourceUsageCommand(
                source_id=source_id,
                access_method=access_method,
                operation=operation,
                content_type=content_type,
                purpose=purpose,
            )
        )
        if not result.decision.allowed:
            assert result.decision.denial_reason is not None
            raise SourceUsageDenied(str(source_id), result.decision.denial_reason)
