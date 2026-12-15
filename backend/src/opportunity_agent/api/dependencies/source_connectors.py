"""Dependency resolution for the configured source connector registry."""

from typing import cast

from fastapi import HTTPException, Request, status

from opportunity_agent.application.ports.connectors.source_connector_registry import (
    SourceConnectorRegistry,
)


def get_source_connector_registry(request: Request) -> SourceConnectorRegistry:
    """Return the registry installed by bootstrap, or fail closed when absent."""
    registry = getattr(request.app.state, "source_connector_registry", None)
    if registry is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Source connector registry is not configured.",
        )
    return cast(SourceConnectorRegistry, registry)


__all__ = ["get_source_connector_registry"]
