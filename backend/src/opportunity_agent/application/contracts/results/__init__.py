"""Application result contracts."""

from .match_decision_results import (
    RecordOpportunityMatchDecisionResult,
    ReleaseCannotLinkConstraintResult,
)
from .source_authorization_results import RecordSourceAuthorizationRevisionResult
from .source_item_ingestion_results import (
    PersistNormalizedSourceItemResult,
    SourceItemPersistenceDisposition,
)
from .source_usage_results import EvaluateSourceUsageResult

__all__ = [
    "EvaluateSourceUsageResult",
    "RecordSourceAuthorizationRevisionResult",
    "PersistNormalizedSourceItemResult",
    "SourceItemPersistenceDisposition",
    "RecordOpportunityMatchDecisionResult",
    "ReleaseCannotLinkConstraintResult",
]
