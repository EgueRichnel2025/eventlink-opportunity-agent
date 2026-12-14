"""Application result contracts."""

from .match_decision_results import (
    RecordOpportunityMatchDecisionResult,
    ReleaseCannotLinkConstraintResult,
)
from .source_item_ingestion_results import (
    PersistNormalizedSourceItemResult,
    SourceItemPersistenceDisposition,
)

__all__ = [
    "PersistNormalizedSourceItemResult",
    "SourceItemPersistenceDisposition",
    "RecordOpportunityMatchDecisionResult",
    "ReleaseCannotLinkConstraintResult",
]
