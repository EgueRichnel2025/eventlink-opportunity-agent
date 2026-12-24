"""Application result contracts."""

from .match_decision_results import (
    RecordOpportunityMatchDecisionResult,
    ReleaseCannotLinkConstraintResult,
)
from .official_opportunity_page_review_results import ReviewOfficialOpportunityPageResult
from .opportunity_match_candidate_results import GenerateOpportunityMatchCandidatesResult
from .opportunity_match_evaluation_results import (
    EvaluateOpportunityMatchCandidateResult,
    OpportunityMatchEvaluationStatus,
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
from .source_item_opportunity_projection_results import (
    OpportunityProjectionOutcome,
    ProjectSourceItemOpportunityResult,
)
from .source_operational_status_results import RecordSourceOperationalStatusResult
from .source_usage_results import EvaluateSourceUsageResult

__all__ = [
    "CheckSourceConnectorHealthResult",
    "DiscoverSourceItemsResult",
    "EvaluateSourceUsageResult",
    "OpportunityProjectionOutcome",
    "PersistNormalizedSourceItemResult",
    "ProjectSourceItemOpportunityResult",
    "GenerateOpportunityMatchCandidatesResult",
    "EvaluateOpportunityMatchCandidateResult",
    "OpportunityMatchEvaluationStatus",
    "RecordOpportunityMatchDecisionResult",
    "RecordSourceAuthorizationRevisionResult",
    "RecordSourceOperationalStatusResult",
    "ReviewOfficialOpportunityPageResult",
    "ReleaseCannotLinkConstraintResult",
    "SourceGovernanceAdministrationResult",
    "SourceItemPersistenceDisposition",
]
