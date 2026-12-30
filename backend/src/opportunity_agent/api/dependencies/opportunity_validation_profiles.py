"""Dependency resolution for owner-only opportunity-validation profile services."""

from typing import cast

from fastapi import HTTPException, Request, status

from opportunity_agent.application.use_cases.opportunity_validation_profiles import (
    ListOpportunityValidationProfileHistory,
    ListOpportunityValidationProfiles,
    ManageOpportunityValidationProfiles,
)


def get_manage_opportunity_validation_profiles(
    request: Request,
) -> ManageOpportunityValidationProfiles:
    """Return the profile management service or fail closed when not installed."""
    service = getattr(request.app.state, "opportunity_validation_profile_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Opportunity validation profile service is not configured.",
        )
    return cast(ManageOpportunityValidationProfiles, service)


def get_list_opportunity_validation_profiles(
    request: Request,
) -> ListOpportunityValidationProfiles:
    """Return the owner-authorized current-registry reader or fail closed."""
    service = getattr(request.app.state, "opportunity_validation_profile_list_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Opportunity validation profile list service is not configured.",
        )
    return cast(ListOpportunityValidationProfiles, service)


def get_list_opportunity_validation_profile_history(
    request: Request,
) -> ListOpportunityValidationProfileHistory:
    """Return the owner-authorized history reader or fail closed."""
    service = getattr(request.app.state, "opportunity_validation_profile_history_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Opportunity validation profile history service is not configured.",
        )
    return cast(ListOpportunityValidationProfileHistory, service)


__all__ = [
    "get_list_opportunity_validation_profile_history",
    "get_list_opportunity_validation_profiles",
    "get_manage_opportunity_validation_profiles",
]
