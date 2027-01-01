"""Authenticated, governed official-page inspection for Akin."""

from datetime import date
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, status

from opportunity_agent.api.dependencies.opportunity_catalog import (
    require_opportunity_catalog_service_token,
)
from opportunity_agent.api.policies.akin_funding_fact_projection import (
    compact_funding_fact_value,
)
from opportunity_agent.api.schemas.requests.akin_official_page_inspection import (
    AkinOfficialPageInspectionRequest,
)
from opportunity_agent.api.schemas.responses.akin_official_page_inspection import (
    AkinOfficialPageFactResponse,
    AkinOfficialPageFieldResponse,
    AkinOfficialPageInspectionResponse,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.use_cases.official_opportunity_verification import (
    InspectOfficialPageForAkin,
)
from opportunity_agent.configuration import OfficialOpportunityReviewSettings
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
)

router = APIRouter(prefix="/api/v1/official-pages", tags=["akin-official-pages"])

# Akin may report compact factual metadata, not source prose or application material.
_REPORTABLE_FACT_FIELDS = frozenset(
    {
        "opportunity.organizer",
        "application.opening_date",
        "application.deadline",
        "application.url",
        "eligibility.countries",
        "opportunity.study_level",
        "opportunity.location",
        "opportunity.duration",
        "opportunity.program_start_date",
        "opportunity.program_end_date",
        "opportunity.cohort_dates",
        "opportunity.dates",
        "eligibility.age",
        "funding.description",
    }
)


def _service(request: Request) -> InspectOfficialPageForAkin:
    service = getattr(request.app.state, "akin_official_page_inspection_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Official-page inspection is not configured.",
        )
    return service


def _provider_settings(request: Request) -> OfficialOpportunityReviewSettings:
    settings = getattr(request.app.state, "official_opportunity_review_settings", None)
    if settings is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Official provider allowlist is not configured.",
        )
    return settings


ServiceDependency = Annotated[InspectOfficialPageForAkin, Depends(_service)]
SettingsDependency = Annotated[OfficialOpportunityReviewSettings, Depends(_provider_settings)]


@router.post(
    "/inspect-for-akin",
    response_model=AkinOfficialPageInspectionResponse,
    dependencies=[Depends(require_opportunity_catalog_service_token)],
)
async def inspect_official_page_for_akin(
    request: AkinOfficialPageInspectionRequest,
    service: ServiceDependency,
    provider_settings: SettingsDependency,
) -> AkinOfficialPageInspectionResponse:
    """Resolve URL host to one operator-approved provider and inspect only that page."""
    try:
        normalized_url = OfficialOpportunityPageFetcher.validate_url(request.page_url)
        hostname = urlsplit(normalized_url).hostname
    except (ValueError, TypeError) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The official provider page URL is invalid.",
        ) from error
    if hostname is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The official provider page URL is invalid.",
        )

    provider = provider_settings.resolve_hostname(hostname)
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No official provider is configured for this exact hostname.",
        )

    try:
        page, assessments, reporting_allowed = await service.execute(
            source_id=EntityId(provider.source_id),
            page_url=normalized_url,
        )
    except SourceUsageDenied as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The official provider has not approved all required page-use operations.",
        ) from error
    except (ValueError, TypeError) as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The official provider page could not be inspected.",
        ) from error

    reportable_fields: list[AkinOfficialPageFieldResponse] = []
    for assessment in assessments:
        if assessment.field_path not in _REPORTABLE_FACT_FIELDS:
            continue
        reportable_facts: list[AkinOfficialPageFactResponse] = []
        for fact in assessment.facts if reporting_allowed else ():
            value = (
                fact.value.isoformat() if isinstance(fact.value, date) else str(fact.value).strip()
            )
            if assessment.field_path == "funding.description":
                compact_value = compact_funding_fact_value(value)
                if compact_value is None:
                    continue
                value = compact_value
            # Keep names, dates, categories, locations, URLs and normalized funding
            # signals compact. Long source prose is omitted, never truncated.
            if not value or len(value) > 240:
                continue
            reportable_facts.append(
                AkinOfficialPageFactResponse(
                    value=value,
                    source_url=fact.source_url,
                    observed_at=fact.observed_at,
                    locator=fact.locator,
                )
            )
        reportable_fields.append(
            AkinOfficialPageFieldResponse(
                field_path=assessment.field_path,
                status=assessment.status.value,
                reason=assessment.reason,
                facts=tuple(reportable_facts),
            )
        )

    return AkinOfficialPageInspectionResponse(
        provider_source_id=str(provider.source_id),
        # Successful execution already passed the mandatory STORE_CONTENT preflight.
        storage_allowed=True,
        reporting_allowed=reporting_allowed,
        page_url=page.final_url,
        fetched_at=page.fetched_at,
        fields=tuple(reportable_fields),
    )


__all__ = ["router"]
