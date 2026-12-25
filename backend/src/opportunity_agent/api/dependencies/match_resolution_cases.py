"""Dependencies for the owner-authorized match-resolution case reader."""

from typing import cast

from fastapi import HTTPException, Request, status

from opportunity_agent.application.use_cases.source_item_matching import (
    ListWaitingMatchResolutionCases,
)


def get_list_waiting_match_resolution_cases(
    request: Request,
) -> ListWaitingMatchResolutionCases:
    """Return the installed service or fail closed when the owner API is unavailable."""
    service = getattr(request.app.state, "match_resolution_case_list_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Match resolution case service is not configured.",
        )
    return cast(ListWaitingMatchResolutionCases, service)


__all__ = ["get_list_waiting_match_resolution_cases"]
