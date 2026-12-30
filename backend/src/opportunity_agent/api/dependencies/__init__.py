"""Reusable FastAPI dependencies."""

from .authentication import get_access_token_verifier, get_authenticated_actor
from .job_history import get_job_history_detail_service, get_job_history_list_service
from .official_opportunity_page_review import (
    get_official_opportunity_page_review_service,
    get_official_opportunity_review_settings,
    get_source_connector_settings,
)
from .opportunity_validation_profiles import (
    get_list_opportunity_validation_profile_history,
    get_list_opportunity_validation_profiles,
    get_manage_opportunity_validation_profiles,
)
from .page_verification import get_manage_opportunity_page_verifications
from .source_connectors import get_source_connector_registry
from .source_governance import (
    get_list_source_governance,
    get_list_source_governance_history,
    get_manage_source_governance,
)
from .web_search import get_search_web_service

__all__ = [
    "get_access_token_verifier",
    "get_authenticated_actor",
    "get_job_history_detail_service",
    "get_job_history_list_service",
    "get_official_opportunity_page_review_service",
    "get_manage_opportunity_validation_profiles",
    "get_list_opportunity_validation_profiles",
    "get_list_opportunity_validation_profile_history",
    "get_official_opportunity_review_settings",
    "get_source_connector_settings",
    "get_source_connector_registry",
    "get_manage_source_governance",
    "get_list_source_governance",
    "get_list_source_governance_history",
    "get_manage_opportunity_page_verifications",
    "get_search_web_service",
]
