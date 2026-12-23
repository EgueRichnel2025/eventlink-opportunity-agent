"""Input to evidence-backed, read-only evaluation of one retrieval candidate."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)


@dataclass(frozen=True, slots=True)
class EvaluateOpportunityMatchCandidateCommand:
    """Compare a candidate canonical pair at the versions observed by retrieval."""

    source_opportunity: CanonicalOpportunity
    candidate: MatchCandidate
    evaluated_at: datetime | None = None
