"""Typed application failures."""

from .application_error import (
    AccessTokenVerificationUnavailable,
    ApplicationError,
    ApplicationResourceNotFound,
    InvalidAccessToken,
    SourceGovernanceActorMismatch,
    SourceGovernancePermissionDenied,
    SourceGovernanceTransitionDenied,
    SourceUsageDenied,
)
from .source_connector_failure import SourceConnectorFailure
from .web_search_provider_failure import WebSearchProviderFailure

__all__ = [
    "AccessTokenVerificationUnavailable",
    "ApplicationError",
    "ApplicationResourceNotFound",
    "InvalidAccessToken",
    "SourceConnectorFailure",
    "WebSearchProviderFailure",
    "SourceGovernanceActorMismatch",
    "SourceGovernancePermissionDenied",
    "SourceGovernanceTransitionDenied",
    "SourceUsageDenied",
]
