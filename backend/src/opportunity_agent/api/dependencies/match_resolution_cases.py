"""Dependencies for owner-authorized match-resolution case readers."""

from typing import cast

from fastapi import HTTPException, Request, status

from opportunity_agent.application.use_cases.source_item_matching import (
    GetMatchResolutionCaseDetail,
    ListOpenMatchResolutionCases,
    ListWaitingMatchResolutionCases,
)


def get_list_waiting_match_resolution_cases(
    request: Request,
) -> ListWaitingMatchResolutionCases:
    """Return the installed waiting-only service or fail closed."""
    service = getattr(request.app.state, "match_resolution_case_list_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Match resolution case service is not configured.",
        )
    return cast(ListWaitingMatchResolutionCases, service)


def get_match_resolution_case_detail(
    request: Request,
) -> GetMatchResolutionCaseDetail:
    """Return the installed detail reader or fail closed when owner access is unavailable."""
    service = getattr(request.app.state, "match_resolution_case_detail_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Match resolution case detail service is not configured.",
        )
    return cast(GetMatchResolutionCaseDetail, service)


def get_list_open_match_resolution_cases(
    request: Request,
) -> ListOpenMatchResolutionCases:
    """Return the installed complete open-queue service or fail closed."""
    service = getattr(request.app.state, "match_resolution_case_open_list_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Open match resolution case service is not configured.",
        )
    return cast(ListOpenMatchResolutionCases, service)


__all__ = [
    "get_match_resolution_case_detail",
    "get_list_open_match_resolution_cases",
    "get_list_waiting_match_resolution_cases",
]
