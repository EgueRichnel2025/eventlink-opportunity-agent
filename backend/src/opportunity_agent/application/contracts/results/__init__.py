"""Application result contracts."""

from .list_opportunity_page_verifications_results import (
    ListOpportunityPageVerificationsResult,
    OpportunityPageVerificationHistoryItem,
)
from .match_decision_results import (
    RecordOpportunityMatchDecisionResult,
    ReleaseCannotLinkConstraintResult,
)
from .match_evaluation_results import RecordOpportunityMatchEvaluationResult
from .match_resolution_case_detail_results import GetMatchResolutionCaseDetailResult
from .match_resolution_case_results import SynchronizeOpportunityMatchResolutionCaseResult
from .match_resolution_evidence_change_results import ProcessMatchResolutionEvidenceChangesResult
from .official_opportunity_page_review_results import ReviewOfficialOpportunityPageResult
from .open_match_resolution_case_results import ListOpenMatchResolutionCasesResult
from .opportunity_match_candidate_results import GenerateOpportunityMatchCandidatesResult
from .opportunity_match_evaluation_results import (
    EvaluateOpportunityMatchCandidateResult,
    OpportunityMatchEvaluationStatus,
)
from .opportunity_page_verification_results import (
    RecordOpportunityPageReviewDecisionResult,
    RecordOpportunityPageVerificationResult,
)
from .opportunity_validation_profile_results import (
    ListOpportunityValidationProfileHistoryResult,
    ListOpportunityValidationProfilesResult,
    OpportunityValidationProfileAdministrationResult,
)
from .persist_opportunity_validation_assessment_results import (
    PersistOpportunityValidationAssessmentResult,
)
from .reevaluate_ready_match_resolution_cases_results import (
    ReevaluateReadyMatchResolutionCasesResult,
)
from .source_authorization_results import RecordSourceAuthorizationRevisionResult
from .source_connector_results import (
    CheckSourceConnectorHealthResult,
    DiscoverSourceItemsResult,
)
from .source_governance_administration_results import SourceGovernanceAdministrationResult
from .source_governance_history_results import ListSourceGovernanceHistoryResult
from .source_governance_list_results import (
    CurrentSourceRegistryItem,
    ListSourceGovernanceResult,
)
from .source_item_deduplication_results import EvaluateSourceItemDeduplicationResult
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
from .waiting_match_resolution_case_results import ListWaitingMatchResolutionCasesResult

__all__ = [
    "CheckSourceConnectorHealthResult",
    "DiscoverSourceItemsResult",
    "EvaluateSourceUsageResult",
    "OpportunityProjectionOutcome",
    "OpportunityPageVerificationHistoryItem",
    "ListOpportunityPageVerificationsResult",
    "ListSourceGovernanceResult",
    "ListSourceGovernanceHistoryResult",
    "GetMatchResolutionCaseDetailResult",
    "ListOpenMatchResolutionCasesResult",
    "ListWaitingMatchResolutionCasesResult",
    "CurrentSourceRegistryItem",
    "RecordOpportunityPageReviewDecisionResult",
    "RecordOpportunityPageVerificationResult",
    "PersistNormalizedSourceItemResult",
    "PersistOpportunityValidationAssessmentResult",
    "EvaluateSourceItemDeduplicationResult",
    "ListOpportunityValidationProfileHistoryResult",
    "ListOpportunityValidationProfilesResult",
    "OpportunityValidationProfileAdministrationResult",
    "ProjectSourceItemOpportunityResult",
    "GenerateOpportunityMatchCandidatesResult",
    "EvaluateOpportunityMatchCandidateResult",
    "OpportunityMatchEvaluationStatus",
    "RecordOpportunityMatchDecisionResult",
    "RecordOpportunityMatchEvaluationResult",
    "SynchronizeOpportunityMatchResolutionCaseResult",
    "ProcessMatchResolutionEvidenceChangesResult",
    "ReevaluateReadyMatchResolutionCasesResult",
    "RecordSourceAuthorizationRevisionResult",
    "RecordSourceOperationalStatusResult",
    "ReleaseCannotLinkConstraintResult",
    "SourceGovernanceAdministrationResult",
    "SourceItemPersistenceDisposition",
    "ReviewOfficialOpportunityPageResult",
]
