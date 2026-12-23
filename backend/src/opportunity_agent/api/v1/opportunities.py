"""User-facing, read-only opportunity catalog route with governance enforcement."""

import json
from dataclasses import asdict
from datetime import date, datetime
from typing import Any, cast

from fastapi import APIRouter, HTTPException, Query, Request, status

from opportunity_agent.api.schemas.responses.opportunity_catalog import (
    OpportunityCatalogItemResponse,
    OpportunityCatalogPageResponse,
)
from opportunity_agent.application.contracts.queries.list_source_items import (
    ListSourceItemsQuery,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.use_cases.source_item_catalog import ListSourceItems
from opportunity_agent.domain.opportunities.policies import OpportunityRelevancePolicy
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.grants_gov_api_connector import (
    GRANTS_GOV_ATTRIBUTION_NOTICE,
)

opportunity_catalog_router = APIRouter(
    prefix="/api/v1/opportunities",
    tags=["opportunity-catalog"],
)


def _temporal(value: date | datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _metadata(item_snippet: str | None) -> dict[str, Any]:
    if item_snippet is None:
        return {}
    try:
        value = json.loads(item_snippet)
    except json.JSONDecodeError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="A stored opportunity record is invalid.",
        ) from error
    if not isinstance(value, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="A stored opportunity record is invalid.",
        )
    return cast(dict[str, Any], value)


@opportunity_catalog_router.get(
    "",
    response_model=OpportunityCatalogPageResponse,
    summary="List approved opportunity publications",
)
async def list_opportunities(
    request: Request,
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=10_000),
    q: str | None = Query(default=None, max_length=120),
) -> OpportunityCatalogPageResponse:
    """Return cached Grants.gov metadata only when display was explicitly approved."""
    source_id = getattr(request.app.state, "opportunity_catalog_source_id", None)
    service = getattr(request.app.state, "opportunity_catalog_service", None)
    if source_id is None or not isinstance(service, ListSourceItems):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The opportunity catalog is not configured.",
        )

    try:
        page = await service.execute(
            ListSourceItemsQuery(
                source_id=cast(EntityId, source_id),
                limit=limit,
                offset=offset,
                search=q,
            )
        )
    except SourceUsageDenied as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The source is not currently approved for display.",
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The opportunity catalog query is invalid.",
        ) from error

    response_items_list: list[OpportunityCatalogItemResponse] = []
    for item in page.items:
        metadata = _metadata(item.snippet)
        classification = OpportunityRelevancePolicy.classify(
            title=item.title,
            metadata=metadata,
        )
        response_items_list.append(
            OpportunityCatalogItemResponse(
                source_item_id=item.source_item_id,
                source_id=item.identity.source_id,
                external_id=item.identity.external_item_id,
                title=item.title,
                agency=item.author_label,
                publication_url=item.identity.canonical_url,
                published_at=_temporal(item.published_at),
                source_updated_at=_temporal(item.source_updated_at),
                retrieved_at=item.retrieved_at,
                metadata=metadata,
                classification=asdict(classification),
                attribution=GRANTS_GOV_ATTRIBUTION_NOTICE,
            )
        )
    response_items = tuple(response_items_list)
    return OpportunityCatalogPageResponse(
        items=response_items,
        limit=page.limit,
        offset=page.offset,
        has_more=page.has_more,
    )


__all__ = ["opportunity_catalog_router"]
