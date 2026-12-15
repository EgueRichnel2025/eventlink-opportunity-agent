"""Application result contracts."""

from .match_decision_results import (
    RecordOpportunityMatchDecisionResult,
    ReleaseCannotLinkConstraintResult,
)
from .source_authorization_results import RecordSourceAuthorizationRevisionResult
from .source_connector_results import (
    CheckSourceConnectorHealthResult,
    DiscoverSourceItemsResult,
)
from .source_governance_administration_results import SourceGovernanceAdministrationResult
from .source_item_ingestion_results import (
    PersistNormalizedSourceItemResult,
    SourceItemPersistenceDisposition,
)
from .source_operational_status_results import RecordSourceOperationalStatusResult
from .source_usage_results import EvaluateSourceUsageResult

__all__ = [
    "CheckSourceConnectorHealthResult",
    "DiscoverSourceItemsResult",
    "EvaluateSourceUsageResult",
    "PersistNormalizedSourceItemResult",
    "RecordOpportunityMatchDecisionResult",
    "RecordSourceAuthorizationRevisionResult",
    "RecordSourceOperationalStatusResult",
    "ReleaseCannotLinkConstraintResult",
    "SourceGovernanceAdministrationResult",
    "SourceItemPersistenceDisposition",
]
