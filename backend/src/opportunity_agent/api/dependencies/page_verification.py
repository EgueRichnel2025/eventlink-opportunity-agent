"""Dependency resolution for project-owner opportunity-page review services."""

from typing import cast

from fastapi import HTTPException, Request, status

from opportunity_agent.application.use_cases.page_verification import (
    ManageOpportunityPageVerifications,
)


def get_manage_opportunity_page_verifications(
    request: Request,
) -> ManageOpportunityPageVerifications:
    """Return the owner-protected page verification service installed at bootstrap."""
    service = getattr(request.app.state, "opportunity_page_verification_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Opportunity page verification service is not configured.",
        )
    return cast(ManageOpportunityPageVerifications, service)


__all__ = ["get_manage_opportunity_page_verifications"]
