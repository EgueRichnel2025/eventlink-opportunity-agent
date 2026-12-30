"""Dependency resolution for governed, transient Web search."""

from typing import cast

from fastapi import HTTPException, Request, status

from opportunity_agent.application.use_cases.search_web import SearchWeb


def get_search_web_service(request: Request) -> SearchWeb:
    service = getattr(request.app.state, "search_web_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Web search service is not configured.",
        )
    return cast(SearchWeb, service)


__all__ = ["get_search_web_service"]
