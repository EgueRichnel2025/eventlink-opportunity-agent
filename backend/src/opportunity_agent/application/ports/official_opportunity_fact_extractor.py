"""Port for deterministic extraction of provider-page fact assessments."""

from typing import Protocol

from opportunity_agent.domain.official_verification.entities import (
    OfficialPageFactAssessment,
    OfficialPageSnapshot,
)


class OfficialOpportunityFactExtractorPort(Protocol):
    """Extract only explicitly labelled facts from one immutable page snapshot."""

    analyzer_version: str

    def extract(self, snapshot: OfficialPageSnapshot) -> tuple[OfficialPageFactAssessment, ...]:
        """Return field-level observations or explicit missing outcomes."""
        ...
