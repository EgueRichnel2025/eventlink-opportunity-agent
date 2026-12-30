"""Bootstrap adapters and components for Opportunity Agent."""

from .access_tokens import install_access_token_verifier
from .job_history import install_job_history_api
from .official_opportunity_page_reviews import install_official_opportunity_page_review_api
from .source_connectors import install_source_connector_registry
from .source_governance import install_source_governance_api
from .web_search import install_web_search_api

__all__ = [
    "install_job_history_api",
    "install_web_search_api",
    "install_access_token_verifier",
    "install_official_opportunity_page_review_api",
    "install_source_connector_registry",
    "install_source_governance_api",
]
