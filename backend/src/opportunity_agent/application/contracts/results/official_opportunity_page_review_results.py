"""Result contract for a governed, in-memory official opportunity page review."""

from dataclasses import dataclass

from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    FieldAssertionAssessment,
)
from opportunity_agent.domain.official_verification.entities import (
    OfficialOpportunityPageReview,
    OfficialPageFactAssessment,
    OfficialPageFactComparison,
    OfficialPageSnapshot,
)


@dataclass(frozen=True, slots=True)
class ReviewOfficialOpportunityPageResult:
    """Page observations and field comparisons; never a global verification verdict."""

    page: OfficialPageSnapshot
    official_assessments: tuple[OfficialPageFactAssessment, ...]
    rss_assessments: tuple[FieldAssertionAssessment, ...]
    comparisons: tuple[OfficialPageFactComparison, ...]
    review: OfficialOpportunityPageReview
    persisted: bool
