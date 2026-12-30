"""Dependency resolution for the owner-only operational Job History API."""

from typing import cast

from fastapi import HTTPException, Request, status

from opportunity_agent.application.use_cases.job_history import GetJobHistory, ListJobHistory


def get_job_history_list_service(request: Request) -> ListJobHistory:
    """Return the installed owner-authorized list reader or fail closed."""
    service = getattr(request.app.state, "job_history_list_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job history service is not configured.",
        )
    return cast(ListJobHistory, service)


def get_job_history_detail_service(request: Request) -> GetJobHistory:
    """Return the installed owner-authorized detail reader or fail closed."""
    service = getattr(request.app.state, "job_history_detail_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job history detail service is not configured.",
        )
    return cast(GetJobHistory, service)


__all__ = ["get_job_history_detail_service", "get_job_history_list_service"]
