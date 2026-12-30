"""Administrative API routes protected by verified identity and owner policy."""

from .job_history import router as job_history_router
from .match_resolution_cases import router as match_resolution_cases_router
from .official_opportunity_page_reviews import (
    router as official_opportunity_page_review_router,
)
from .opportunity_validation_profiles import router as opportunity_validation_profiles_router
from .page_verification import router as opportunity_page_verification_router
from .source_governance import router as source_governance_router

__all__ = [
    "job_history_router",
    "match_resolution_cases_router",
    "official_opportunity_page_review_router",
    "opportunity_page_verification_router",
    "opportunity_validation_profiles_router",
    "source_governance_router",
]
