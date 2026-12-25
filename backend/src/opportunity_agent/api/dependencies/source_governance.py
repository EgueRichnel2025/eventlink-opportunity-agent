"""Dependency resolution for the administrative source-governance service."""

from typing import cast

from fastapi import HTTPException, Request, status

from opportunity_agent.application.use_cases.source_governance import (
    ListSourceGovernance,
    ListSourceGovernanceHistory,
    ManageSourceGovernance,
)


def get_manage_source_governance(request: Request) -> ManageSourceGovernance:
    """Return the service installed by bootstrap, or fail closed when absent."""
    service = getattr(request.app.state, "source_governance_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Source governance service is not configured.",
        )
    return cast(ManageSourceGovernance, service)


def get_list_source_governance_history(request: Request) -> ListSourceGovernanceHistory:
    """Return the owner-authorized history reader or fail closed when absent."""
    service = getattr(request.app.state, "source_governance_history_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Source governance history service is not configured.",
        )
    return cast(ListSourceGovernanceHistory, service)


def get_list_source_governance(request: Request) -> ListSourceGovernance:
    """Return the owner-authorized registry reader or fail closed when absent."""
    service = getattr(request.app.state, "source_governance_list_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Source governance list service is not configured.",
        )
    return cast(ListSourceGovernance, service)


__all__ = [
    "get_list_source_governance",
    "get_list_source_governance_history",
    "get_manage_source_governance",
]
