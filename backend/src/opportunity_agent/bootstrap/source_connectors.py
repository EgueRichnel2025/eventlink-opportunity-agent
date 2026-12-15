"""Install the operator-configured source connector registry into FastAPI."""

from fastapi import FastAPI

from opportunity_agent.configuration import SourceConnectorSettings
from opportunity_agent.connectors.static_source_connector_registry import (
    StaticSourceConnectorRegistry,
)


def install_source_connector_registry(
    app: FastAPI,
    settings: SourceConnectorSettings,
) -> StaticSourceConnectorRegistry:
    """Install the fixed connector allowlist and close its transports on shutdown.

    An empty configuration deliberately installs an empty registry. Reinstallation
    is refused so that replacing an active registry cannot leak HTTP clients.
    """
    if getattr(app.state, "source_connector_registry", None) is not None:
        raise RuntimeError("A source connector registry is already installed.")

    registry = settings.create_registry()
    app.state.source_connector_registry = registry
    app.router.on_shutdown.append(registry.aclose)
    return registry


__all__ = ["install_source_connector_registry"]
