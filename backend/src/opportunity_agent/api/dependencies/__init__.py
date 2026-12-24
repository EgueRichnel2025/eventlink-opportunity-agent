"""Reusable FastAPI dependencies."""

from .authentication import get_access_token_verifier, get_authenticated_actor
from .official_opportunity_page_review import (
    get_official_opportunity_page_review_service,
    get_official_opportunity_review_settings,
    get_source_connector_settings,
)
from .source_connectors import get_source_connector_registry
from .source_governance import get_manage_source_governance

__all__ = [
    "get_access_token_verifier",
    "get_official_opportunity_page_review_service",
    "get_official_opportunity_review_settings",
    "get_source_connector_settings",
    "get_authenticated_actor",
    "get_source_connector_registry",
    "get_manage_source_governance",
]
