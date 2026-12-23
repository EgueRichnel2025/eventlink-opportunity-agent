"""Results for retrieval-only opportunity match candidate generation."""

from dataclasses import dataclass

from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate


@dataclass(frozen=True, slots=True)
class GenerateOpportunityMatchCandidatesResult:
    """New and previously recorded retrieval observations for one source version."""

    candidates: tuple[MatchCandidate, ...]
    created_count: int
    already_recorded_count: int
