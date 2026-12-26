"""Owner-only route for reviewing an RSS lead against an allowlisted provider page."""

from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from opportunity_agent.api.dependencies import get_authenticated_actor
from opportunity_agent.api.dependencies.official_opportunity_page_review import (
    get_official_opportunity_page_review_service,
    get_official_opportunity_review_settings,
    get_source_connector_settings,
)
from opportunity_agent.api.schemas.requests.official_opportunity_page_review import (
    ReviewOfficialOpportunityPageRequest,
)
from opportunity_agent.api.schemas.responses.official_opportunity_page_review import (
    OfficialOpportunityPageReviewResponse,
    OfficialPageFieldComparisonResponse,
)
from opportunity_agent.application.contracts.commands.review_official_opportunity_page import (
    ReviewOfficialOpportunityPageCommand,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernancePermissionDenied,
    SourceUsageDenied,
)
from opportunity_agent.application.use_cases.official_opportunity_verification import (
    ReviewOfficialOpportunityPage,
)
from opportunity_agent.configuration import (
    OfficialOpportunityReviewSettings,
    RssFeedSourceSettings,
    SourceConnectorSettings,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
)
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
)
from opportunity_agent.integrations.rss_opportunity_metadata_extractor import (
    RssOpportunityMetadataExtractor,
)

router = APIRouter(
    prefix="/api/v1/admin/opportunity-page-reviews",
    tags=["official-opportunity-page-reviews"],
)

ActorDependency = Annotated[AuthenticatedActor, Depends(get_authenticated_actor)]
ServiceDependency = Annotated[
    ReviewOfficialOpportunityPage,
    Depends(get_official_opportunity_page_review_service),
]
ProviderSettingsDependency = Annotated[
    OfficialOpportunityReviewSettings,
    Depends(get_official_opportunity_review_settings),
]
ConnectorSettingsDependency = Annotated[
    SourceConnectorSettings,
    Depends(get_source_connector_settings),
]

_PROVIDER_PURPOSE = "opportunity_official_provider_verification"
_RSS_PURPOSE = "opportunity_discovery"


def _resolve_provider_hostname(
    url: str,
    settings: OfficialOpportunityReviewSettings,
) -> tuple[str, EntityId]:
    """Resolve a URL only through the exact host/source mapping set by the operator."""
    normalized_url = OfficialOpportunityPageFetcher.validate_url(url)
    try:
        hostname = urlsplit(normalized_url).hostname
    except ValueError as error:
        raise InvalidValueObject("Provider page URL is malformed.") from error
    if hostname is None:
        raise InvalidValueObject("Provider page URL does not contain a hostname.")
    provider = settings.resolve_hostname(hostname)
    if provider is None:
        raise InvalidValueObject("Provider page hostname is not in the official allowlist.")
    return provider.hostname, EntityId(provider.source_id)


def _resolve_rss_feed(
    source_id: UUID,
    settings: SourceConnectorSettings,
) -> RssFeedSourceSettings:
    """Bind a requested RSS source ID to one configured operator-owned feed."""
    feed = next((item for item in settings.rss_feeds if item.source_id == source_id), None)
    if feed is None:
        raise InvalidValueObject("RSS source ID is not in the configured feed allowlist.")
    return feed


def _translate_review_error(error: Exception) -> HTTPException:
    """Map expected application failures to generic, non-sensitive HTTP responses."""
    if isinstance(error, (SourceGovernancePermissionDenied, SourceUsageDenied)):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The authenticated owner or source policy does not permit this review.",
        )
    if isinstance(error, ApplicationResourceNotFound):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested RSS source item or assertion batch does not exist.",
        )
    if isinstance(error, (InvalidValueObject, InvariantViolation, ValueError)):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The official provider page review request is invalid.",
        )
    raise error


@router.post(
    "",
    response_model=OfficialOpportunityPageReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Review an RSS opportunity lead against its official provider page",
)
async def review_official_opportunity_page(
    request: ReviewOfficialOpportunityPageRequest,
    actor: ActorDependency,
    service: ServiceDependency,
    provider_settings: ProviderSettingsDependency,
    connector_settings: ConnectorSettingsDependency,
) -> OfficialOpportunityPageReviewResponse:
    """Review one configured RSS item; provider identity and scopes are server-resolved."""
    try:
        expected_hostname, official_source_id = _resolve_provider_hostname(
            request.provider_page_url,
            provider_settings,
        )
        rss_feed = _resolve_rss_feed(request.rss_source_id, connector_settings)
        extractor = RssOpportunityMetadataExtractor()
        result = await service.execute(
            ReviewOfficialOpportunityPageCommand(
                actor=actor,
                official_source_id=official_source_id,
                official_expected_hostname=expected_hostname,
                official_page_url=request.provider_page_url,
                official_purpose=_PROVIDER_PURPOSE,
                rss_source_id=EntityId(request.rss_source_id),
                rss_access_method=SourceAccessMethod.PUBLIC_FEED,
                rss_content_type=rss_feed.content_type,
                rss_purpose=_RSS_PURPOSE,
                source_item_id=EntityId(request.source_item_id),
                source_item_version=request.source_item_version,
                rss_analyzer_version=extractor.analyzer_version,
                rss_prompt_version=extractor.prompt_version,
                rss_schema_version=extractor.schema_version,
            )
        )
    except (
        ApplicationResourceNotFound,
        SourceGovernancePermissionDenied,
        SourceUsageDenied,
        InvalidValueObject,
        InvariantViolation,
        ValueError,
    ) as error:
        raise _translate_review_error(error) from error

    review = result.review
    return OfficialOpportunityPageReviewResponse(
        review_id=UUID(str(review.review_id)),
        official_source_id=UUID(str(review.official_source_id)),
        rss_source_id=UUID(str(review.rss_source_id)),
        source_item_id=UUID(str(review.source_item_id)),
        source_item_version=review.source_item_version,
        provider_page_url=review.final_url,
        reviewed_at=review.reviewed_at,
        comparisons=tuple(
            OfficialPageFieldComparisonResponse(
                field_path=comparison.field_path,
                status=comparison.status.value,
                reason=comparison.reason,
            )
            for comparison in result.comparisons
        ),
    )


__all__ = ["router"]
