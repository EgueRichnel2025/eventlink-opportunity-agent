"""Application-owned contract for source-item assertion extraction."""

from datetime import datetime
from typing import Protocol

from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    FieldAssertionAssessment,
)
from opportunity_agent.domain.source_items.entities.source_item import SourceItem


class SourceItemAssertionExtractor(Protocol):
    """Produce evidence-bound field assessments from one immutable source version."""

    analyzer_version: str
    prompt_version: str
    schema_version: str
    trusted_identity_field_paths: frozenset[str]

    def extract(
        self,
        source_item: SourceItem,
        *,
        extracted_at: datetime | None = None,
    ) -> tuple[FieldAssertionAssessment, ...]:
        """Return every supported field outcome for the supplied source version."""
        ...
