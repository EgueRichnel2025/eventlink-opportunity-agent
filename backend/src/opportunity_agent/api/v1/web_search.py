"""Authenticated endpoint for governed, transient external Web search."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from opportunity_agent.api.dependencies.opportunity_catalog import (
    require_opportunity_catalog_service_token,
)
from opportunity_agent.api.dependencies.web_search import get_search_web_service
from opportunity_agent.api.schemas.requests.web_search import WebSearchRequestBody
from opportunity_agent.api.schemas.responses.web_search import (
    WebSearchHitResponse,
    WebSearchResponseBody,
)
from opportunity_agent.application.contracts.web_search import WebSearchRequest
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceUsageDenied,
    WebSearchProviderFailure,
)
from opportunity_agent.application.use_cases.search_web import SearchWeb
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)

router = APIRouter(prefix="/api/v1/search", tags=["web-search"])
ServiceDependency = Annotated[SearchWeb, Depends(get_search_web_service)]


@router.post(
    "/web",
    response_model=WebSearchResponseBody,
    dependencies=[Depends(require_opportunity_catalog_service_token)],
)
async def search_web(
    request: WebSearchRequestBody,
    service: ServiceDependency,
) -> WebSearchResponseBody:
    """Return transient search leads to authenticated EventLink service consumers."""
    try:
        result = await service.execute(
            source_id=EntityId(request.source_id),
            request=WebSearchRequest(
                query=request.query,
                max_results=request.max_results,
                topic=request.topic,
            ),
        )
    except SourceUsageDenied as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The search source is not currently authorized for this operation.",
        ) from error
    except ApplicationResourceNotFound as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested search provider is not configured.",
        ) from error
    except WebSearchProviderFailure as error:
        status_code = (
            status.HTTP_429_TOO_MANY_REQUESTS
            if error.operational_status is OperationalStatus.RATE_LIMITED
            else status.HTTP_503_SERVICE_UNAVAILABLE
            if error.operational_status is OperationalStatus.AUTH_REQUIRED
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(
            status_code=status_code,
            detail="The external search provider could not complete the request.",
        ) from error

    return WebSearchResponseBody(
        source_id=result.source_id,
        provider_id=result.provider_id,
        query=result.query,
        retrieved_at=result.retrieved_at,
        results=[
            WebSearchHitResponse(
                title=hit.title,
                url=hit.url,
                content=hit.content,
                score=hit.score,
                published_date=hit.published_date,
            )
            for hit in result.results
        ],
        credits_used=result.credits_used,
    )


__all__ = ["router"]
