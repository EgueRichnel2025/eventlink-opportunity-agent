"""Validated HTTP request contracts."""

from .edx_course_discovery import EdXCourseDiscoveryRequest
from .official_opportunity_page_review import ReviewOfficialOpportunityPageRequest
from .opportunity_validation_profiles import (
    CreateOpportunityValidationProfileRequest,
    OpportunityValidationProfileChangeRequest,
)
from .source_governance import (
    ApprovedUseRequest,
    ApproveSourceRequest,
    RegisterSourceRequest,
    SourceGovernanceChangeRequest,
)

__all__ = [
    "CreateOpportunityValidationProfileRequest",
    "EdXCourseDiscoveryRequest",
    "OpportunityValidationProfileChangeRequest",
    "OpportunityPageReviewRequest",
    "ApproveSourceRequest",
    "ReviewOfficialOpportunityPageRequest",
    "ApprovedUseRequest",
    "RegisterSourceRequest",
    "SourceGovernanceChangeRequest",
]

from .page_verification import OpportunityPageReviewRequest
