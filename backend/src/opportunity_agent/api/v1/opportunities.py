"""User-facing, read-only opportunity catalog route with governance enforcement."""

import json
from datetime import date, datetime
from typing import Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from opportunity_agent.api.dependencies.opportunity_catalog import (
    require_opportunity_catalog_service_token,
)
from opportunity_agent.api.schemas.requests.edx_course_discovery import (
    EdXCourseDiscoveryRequest,
)
from opportunity_agent.api.schemas.responses.opportunity_catalog import (
    OpportunityCatalogItemResponse,
    OpportunityCatalogPageResponse,
    OpportunityClassificationEvidenceResponse,
    OpportunityClassificationResponse,
)
from opportunity_agent.application.contracts.queries.list_source_items import (
    ListSourceItemsQuery,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.application.use_cases.source_item_catalog import ListSourceItems
from opportunity_agent.domain.opportunities.policies import OpportunityRelevancePolicy
from opportunity_agent.domain.opportunities.value_objects.opportunity_classification import (
    OpportunityClassification,
)
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id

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


def _classification_response(
    classification: OpportunityClassification,
) -> OpportunityClassificationResponse:
    """Map domain classification to the intentionally smaller public API contract."""
    return OpportunityClassificationResponse(
        classifier_version=classification.classifier_version,
        opportunity_type=classification.opportunity_type,
        target_audience=classification.target_audience,
        audience_segments=classification.audience_segments,
        student_relevance=classification.student_relevance,
        student_relevance_score=classification.student_relevance_score,
        international_individual_eligibility=(classification.international_individual_eligibility),
        international_organization_eligibility=(
            classification.international_organization_eligibility
        ),
        eligibility_notice=(
            "Éligibilité : informations à confirmer. La source ne permet pas de déterminer "
            "avec certitude si votre profil correspond aux candidats admissibles. "
            "Consultez les conditions officielles avant de postuler."
            if classification.opportunity_type != "INSTITUTIONAL_FUNDING"
            and classification.international_individual_eligibility
            in {"NOT_STATED", "CONFLICTING_SIGNALS"}
            else None
        ),
        foreign_components_allowed=classification.foreign_components_allowed,
        funding_coverage=classification.funding_coverage,
        confidence=classification.confidence,
        evidence=tuple(
            OpportunityClassificationEvidenceResponse(
                field=evidence.field,
                explanation=evidence.explanation,
            )
            for evidence in classification.evidence
        ),
    )


@opportunity_catalog_router.get(
    "",
    response_model=OpportunityCatalogPageResponse,
    summary="List approved opportunity publications",
    dependencies=[Depends(require_opportunity_catalog_service_token)],
)
async def list_opportunities(
    request: Request,
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0, le=10_000),
    q: str | None = Query(default=None, max_length=120),
) -> OpportunityCatalogPageResponse:
    """Return cached metadata only from sources with explicit display approval."""
    source_ids = getattr(request.app.state, "opportunity_catalog_source_ids", ())
    service = getattr(request.app.state, "opportunity_catalog_service", None)
    if not source_ids or not isinstance(service, ListSourceItems):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The opportunity catalog is not configured.",
        )

    try:
        page = await service.execute(
            ListSourceItemsQuery(
                source_ids=tuple(cast(EntityId, source_id) for source_id in source_ids),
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
        attribution = metadata.get("required_attribution")
        if not isinstance(attribution, str) or not attribution.strip():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="A source publication is missing its required attribution notice.",
            )
        classification = _classification_response(
            OpportunityRelevancePolicy.classify(
                title=item.title,
                metadata=metadata,
            )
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
                classification=classification,
                attribution=attribution.strip(),
            )
        )
    response_items = tuple(response_items_list)
    return OpportunityCatalogPageResponse(
        items=response_items,
        limit=page.limit,
        offset=page.offset,
        has_more=page.has_more,
    )


@opportunity_catalog_router.post(
    "/edx/discover",
    response_model=OpportunityCatalogPageResponse,
    summary="Search the configured edX catalog on demand",
    dependencies=[Depends(require_opportunity_catalog_service_token)],
)
async def discover_edx_courses(
    request: Request,
    body: EdXCourseDiscoveryRequest,
    response: Response,
) -> OpportunityCatalogPageResponse:
    """Run a bounded, user-triggered discovery against the one approved edX catalog."""
    connector_settings = getattr(request.app.state, "source_connector_settings", None)
    edx_settings = getattr(connector_settings, "edx_course_catalog", None)
    discovery_service = getattr(request.app.state, "edx_course_discovery_service", None)
    if edx_settings is None or discovery_service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The approved edX Course Catalog API is not configured.",
        )

    source_id = EntityId(edx_settings.source_id)
    query_id = new_entity_id()
    job_id = new_entity_id()
    cursor_scope_id = new_entity_id()
    page_limit = min(edx_settings.max_results_per_discovery, 100)
    max_pages = 5
    scanned_pages = 0
    matched_items = 0

    try:
        for _ in range(max_pages):
            discovery_result = await discovery_service.discover(
                source_id=source_id,
                purpose="course_catalog_discovery",
                job_id=job_id,
                query_id=query_id,
                cursor_scope_id=cursor_scope_id,
                limit=page_limit,
                keyword=body.query,
            )
            scanned_pages += 1
            matched_items += len(discovery_result.discovery.items)
            pagination = discovery_result.discovery.pagination
            if (
                pagination is None
                or pagination.next_start_record_num == 0
                or matched_items >= body.limit
            ):
                break
    except SourceUsageDenied as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The edX source is not currently approved for discovery or storage.",
        ) from error
    except SourceConnectorFailure as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The edX API could not complete the requested discovery.",
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The edX discovery request is invalid.",
        ) from error

    response.headers["X-EdX-Discovery-Pages"] = str(scanned_pages)
    response.headers["X-EdX-Discovery-Matched"] = str(matched_items)
    response.headers["X-EdX-Discovery-Truncated"] = str(
        scanned_pages == max_pages and matched_items < body.limit
    ).lower()
    # The existing read endpoint applies REDISTRIBUTE_CONTENT governance and
    # returns only compact source metadata with official attribution.
    return await list_opportunities(
        request=request,
        limit=body.limit,
        offset=0,
        q=body.query,
    )


@opportunity_catalog_router.get(
    "/by-id/{source_item_id}",
    response_model=OpportunityCatalogItemResponse,
    summary="Get one approved opportunity by its stable source item ID",
    dependencies=[Depends(require_opportunity_catalog_service_token)],
)
async def get_opportunity_by_id(
    request: Request,
    source_item_id: UUID,
) -> OpportunityCatalogItemResponse:
    """Resolve one stable ID without pagination and re-check its source's display grant."""
    source_ids = getattr(request.app.state, "opportunity_catalog_source_ids", ())
    service = getattr(request.app.state, "opportunity_catalog_service", None)
    if not source_ids or not isinstance(service, ListSourceItems):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The opportunity catalog is not configured.",
        )
    try:
        item = await service.get_current(
            source_ids=tuple(cast(EntityId, source_id) for source_id in source_ids),
            source_item_id=EntityId(source_item_id),
        )
    except SourceUsageDenied as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The source is not currently approved for display.",
        ) from error
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested opportunity is not available in the approved catalog.",
        )
    metadata = _metadata(item.snippet)
    attribution = metadata.get("required_attribution")
    if not isinstance(attribution, str) or not attribution.strip():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="A source publication is missing its required attribution notice.",
        )
    classification = _classification_response(
        OpportunityRelevancePolicy.classify(title=item.title, metadata=metadata)
    )
    return OpportunityCatalogItemResponse(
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
        classification=classification,
        attribution=attribution.strip(),
    )


__all__ = ["opportunity_catalog_router"]
