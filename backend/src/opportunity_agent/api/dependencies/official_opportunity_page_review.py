"""Fail-closed dependencies for owner-only official opportunity page reviews."""

from typing import cast

from fastapi import HTTPException, Request, status

from opportunity_agent.application.use_cases.official_opportunity_verification import (
    ReviewOfficialOpportunityPage,
)
from opportunity_agent.configuration import (
    OfficialOpportunityReviewSettings,
    SourceConnectorSettings,
)


def get_official_opportunity_page_review_service(request: Request) -> ReviewOfficialOpportunityPage:
    """Return the review use case installed by bootstrap, or fail closed."""
    service = getattr(request.app.state, "official_opportunity_page_review_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Official opportunity page review is not configured.",
        )
    return cast(ReviewOfficialOpportunityPage, service)


def get_official_opportunity_review_settings(request: Request) -> OfficialOpportunityReviewSettings:
    """Return the trusted provider hostname allowlist from application bootstrap."""
    settings = getattr(request.app.state, "official_opportunity_review_settings", None)
    if settings is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Official provider allowlist is not configured.",
        )
    return cast(OfficialOpportunityReviewSettings, settings)


def get_source_connector_settings(request: Request) -> SourceConnectorSettings:
    """Return operator-owned source bindings used to validate the RSS source ID."""
    settings = getattr(request.app.state, "source_connector_settings", None)
    if settings is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Source connector settings are not configured.",
        )
    return cast(SourceConnectorSettings, settings)


__all__ = [
    "get_official_opportunity_page_review_service",
    "get_official_opportunity_review_settings",
    "get_source_connector_settings",
]
