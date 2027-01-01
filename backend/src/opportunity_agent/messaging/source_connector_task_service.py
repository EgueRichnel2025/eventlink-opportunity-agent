"""Compose governed source connector workflows for background task execution."""

import hashlib
import logging
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from sqlalchemy.exc import (
    InterfaceError,
    OperationalError,
)
from sqlalchemy.exc import TimeoutError as SqlAlchemyTimeoutError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.application.contracts.commands import (
    ProcessMatchResolutionEvidenceChangesCommand,
    ReevaluateReadyMatchResolutionCasesCommand,
)
from opportunity_agent.application.contracts.commands.check_source_connector_health import (
    CheckSourceConnectorHealthCommand,
)
from opportunity_agent.application.contracts.commands.discover_source_items import (
    DiscoverSourceItemsCommand,
)
from opportunity_agent.application.contracts.commands.evaluate_opportunity_match_candidate import (
    EvaluateOpportunityMatchCandidateCommand,
)
from opportunity_agent.application.contracts.commands.evaluate_source_item_deduplication import (
    EvaluateSourceItemDeduplicationCommand,
)
from opportunity_agent.application.contracts.commands.evaluate_source_item_validation import (
    EvaluateSourceItemValidationCommand,
)
from opportunity_agent.application.contracts.commands.evaluate_source_usage import (
    EvaluateSourceUsageCommand,
)
from opportunity_agent.application.contracts.commands.extract_source_item_assertions import (
    ExtractSourceItemAssertionsCommand,
)
from opportunity_agent.application.contracts.commands.generate_opportunity_match_candidates import (
    GenerateOpportunityMatchCandidatesCommand,
)
from opportunity_agent.application.contracts.commands.inspect_official_opportunity_page import (
    InspectOfficialOpportunityPageCommand,
)
from opportunity_agent.application.contracts.commands.project_source_item_opportunity import (
    ProjectSourceItemOpportunityCommand,
)
from opportunity_agent.application.contracts.commands.record_opportunity_match_decision import (
    RecordOpportunityMatchDecisionCommand,
)
from opportunity_agent.application.contracts.commands.record_opportunity_match_evaluation import (
    RecordOpportunityMatchEvaluationCommand,
)
from opportunity_agent.application.contracts.commands.record_opportunity_page_verification import (
    RecordOpportunityPageVerificationCommand,
)
from opportunity_agent.application.contracts.commands.sync_match_resolution_case import (
    SynchronizeOpportunityMatchResolutionCaseCommand,
)
from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.application.contracts.results import (
    OpportunityProjectionOutcome,
    ProjectSourceItemOpportunityResult,
)
from opportunity_agent.application.contracts.results.source_connector_results import (
    CheckSourceConnectorHealthResult,
    DiscoverSourceItemsResult,
)
from opportunity_agent.application.contracts.source_discovery_cursor import SourceDiscoveryCursor
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.application.ports.connectors.source_connector import SourceConnector
from opportunity_agent.application.ports.connectors.source_connector_registry import (
    SourceConnectorRegistry,
)
from opportunity_agent.application.use_cases.opportunity_projection import (
    ProjectSourceItemOpportunity,
)
from opportunity_agent.application.use_cases.page_verification import (
    RecordOpportunityPageVerification,
    inspect_official_opportunity_page,
)
from opportunity_agent.application.use_cases.source_connectors import (
    CheckSourceConnectorHealth,
    DiscoverSourceItems,
)
from opportunity_agent.application.use_cases.source_governance import (
    EvaluateSourceUsage,
    RecordSourceOperationalStatus,
)
from opportunity_agent.application.use_cases.source_item_deduplication import (
    EvaluateSourceItemDeduplication,
)
from opportunity_agent.application.use_cases.source_item_extraction import (
    ExtractSourceItemAssertions,
)
from opportunity_agent.application.use_cases.source_item_ingestion import (
    PersistNormalizedSourceItem,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    EvaluateOpportunityMatchCandidate,
    GenerateOpportunityMatchCandidates,
    ProcessMatchResolutionEvidenceChanges,
    RecordOpportunityMatchDecision,
    RecordOpportunityMatchEvaluation,
    ReevaluateReadyMatchResolutionCases,
    SynchronizeOpportunityMatchResolutionCase,
)
from opportunity_agent.application.use_cases.source_item_validation import (
    EvaluateSourceItemValidation,
)
from opportunity_agent.configuration import ValidationEngineRolloutSettings
from opportunity_agent.domain.matching.entities.match_resolution_acquisition_attempt import (
    MatchResolutionAcquisitionOutcome,
)
from opportunity_agent.domain.matching.entities.source_item_deduplication_decision import (
    SourceItemDeduplicationDecision,
)
from opportunity_agent.domain.matching.policies.match_resolution_acquisition_budget import (
    MatchResolutionAcquisitionBudget,
)
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.source_item_deduplication_outcome import (
    SourceItemDeduplicationOutcome,
)
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.entities.page_verification import PageInspectionStatus
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    UsageDenialReason,
)
from opportunity_agent.domain.source_governance.value_objects import normalize_approved_host
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceOperation,
)
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.integrations.edx_course_catalog_metadata_extractor import (
    EdXCourseCatalogMetadataExtractor,
)
from opportunity_agent.integrations.eu_funding_tenders_metadata_extractor import (
    EUFundingTendersMetadataExtractor,
)
from opportunity_agent.integrations.grants_gov_metadata_extractor import (
    GrantsGovMetadataExtractor,
)
from opportunity_agent.integrations.grants_watch_metadata_extractor import (
    GrantsWatchMetadataExtractor,
)
from opportunity_agent.integrations.himalayas_metadata_extractor import HimalayasMetadataExtractor
from opportunity_agent.integrations.himalayas_remote_jobs_api_connector import (
    HimalayasRemoteJobsApiConnector,
)
from opportunity_agent.integrations.jobicy_api_connector import JobicyApiConnector
from opportunity_agent.integrations.jobicy_metadata_extractor import JobicyMetadataExtractor
from opportunity_agent.integrations.jubajobs_metadata_extractor import JubaJobsMetadataExtractor
from opportunity_agent.integrations.leboursier_metadata_extractor import LeBoursierMetadataExtractor
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
)
from opportunity_agent.integrations.opportunities_for_africans_metadata_extractor import (
    OpportunitiesForAfricansMetadataExtractor,
)
from opportunity_agent.integrations.rss_opportunity_metadata_extractor import (
    RssOpportunityMetadataExtractor,
)
from opportunity_agent.integrations.ted_notices_metadata_extractor import (
    TedNoticesMetadataExtractor,
)
from opportunity_agent.integrations.the_stack_metadata_extractor import TheStackMetadataExtractor
from opportunity_agent.integrations.world_bank_procurement_metadata_extractor import (
    WorldBankProcurementMetadataExtractor,
)
from opportunity_agent.persistence.errors import PersistenceConcurrencyConflict
from opportunity_agent.persistence.repositories.himalayas_listing_statuses import (
    SqlAlchemyHimalayasListingStatusRepository,
)
from opportunity_agent.persistence.repositories.jobicy_listing_statuses import (
    SqlAlchemyJobicyListingStatusRepository,
)
from opportunity_agent.persistence.transactions.catalog_unit_of_work import (
    SqlAlchemyCatalogUnitOfWork,
)
from opportunity_agent.persistence.transactions.matching_unit_of_work import (
    SqlAlchemyMatchingUnitOfWork,
)
from opportunity_agent.persistence.transactions.source_assertion_unit_of_work import (
    SqlAlchemySourceAssertionUnitOfWork,
)

logger = logging.getLogger(__name__)


def _is_transient_acquisition_status(status: OperationalStatus) -> bool:
    """Retry only connector failures that are plausibly temporary."""
    return status in {OperationalStatus.RATE_LIMITED, OperationalStatus.UNAVAILABLE}


def _is_transient_acquisition_denial(
    reason: UsageDenialReason,
    status: OperationalStatus | None,
) -> bool:
    """Retry initial health-check gaps, rate limiting, and temporary unavailability."""
    return reason is UsageDenialReason.SOURCE_NOT_OPERATIONAL and status in {
        None,
        OperationalStatus.DEGRADED,
        OperationalStatus.RATE_LIMITED,
        OperationalStatus.UNAVAILABLE,
    }


def _is_transient_acquisition_workflow_error(error: Exception) -> bool:
    """Recognize database connection/availability failures safe for bounded retry."""
    return isinstance(error, (OperationalError, InterfaceError, SqlAlchemyTimeoutError))


def _acquisition_usage_denial_error_code(
    reason: UsageDenialReason,
    status: OperationalStatus | None,
) -> str:
    """Keep the operational state visible in the bounded attempt audit code."""
    if reason is UsageDenialReason.SOURCE_NOT_OPERATIONAL:
        status_label = status.value if status is not None else "UNKNOWN"
        return f"{reason.value}_{status_label}"
    return reason.value


IDENTITY_RESOLUTION_EVIDENCE_ACQUISITION_PURPOSE = "identity_resolution_evidence_acquisition"
IDENTITY_RESOLUTION_DISCOVERY_LIMIT = 10
IDENTITY_RESOLUTION_MAX_EMPTY_PAGES_PER_ATTEMPT = 3


class SourceConnectorTaskService:
    """Build one short-lived application workflow per queued source task."""

    def __init__(
        self,
        registry: SourceConnectorRegistry,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        validation_engine_settings: ValidationEngineRolloutSettings | None = None,
    ) -> None:
        self._registry = registry
        self._session_factory = session_factory
        self._validation_engine_settings = (
            validation_engine_settings or ValidationEngineRolloutSettings()
        )

    def _unit_of_work(self) -> SqlAlchemyCatalogUnitOfWork:
        return SqlAlchemyCatalogUnitOfWork(self._session_factory)

    async def _link_source_item_to_canonical(
        self,
        *,
        source_item: SourceItem,
        decision: SourceItemDeduplicationDecision,
    ) -> CanonicalOpportunity:
        """Attach validated provenance to the exact canonical target selected by Stage B."""
        target_id = decision.selected_opportunity_id
        target_version = decision.selected_opportunity_version
        if target_id is None or target_version is None:
            raise InvariantViolation(
                "PRECANONICAL_LINK_TARGET_REQUIRED",
                "A LINK_TO_EXISTING decision must include an exact canonical target.",
            )

        at = datetime.now(UTC)
        async with self._unit_of_work() as transaction:
            current_source = await transaction.source_items.get_current(
                source_item.source_item_id,
                for_update=True,
            )
            if current_source is None or current_source.version != source_item.version:
                raise PersistenceConcurrencyConflict(
                    "The Source Item changed before its validated canonical link was applied."
                )

            existing_links = await transaction.opportunities.list_current_for_source_item(
                source_item.source_item_id
            )
            if len(existing_links) > 1:
                raise InvariantViolation(
                    "SOURCE_ITEM_HAS_MULTIPLE_CANONICAL_LINKS",
                    "A Source Item cannot be attached to multiple current canonical opportunities.",
                )
            if existing_links and existing_links[0].opportunity_id != target_id:
                raise InvariantViolation(
                    "SOURCE_ITEM_ALREADY_LINKED_TO_DIFFERENT_CANONICAL",
                    "Stage B selected a target different from the Source Item's existing link.",
                )

            current = await transaction.opportunities.get_current(target_id, for_update=True)
            if current is None:
                raise InvariantViolation(
                    "PRECANONICAL_LINK_TARGET_MISSING",
                    "The canonical target selected by Stage B no longer exists.",
                )

            linked_source_version = await transaction.opportunities.get_linked_source_item_version(
                target_id,
                source_item.source_item_id,
            )
            if linked_source_version == source_item.version:
                # A previous attempt may have committed the link before the worker retried.
                await transaction.commit()
                return current
            if linked_source_version is not None:
                if linked_source_version > source_item.version:
                    raise PersistenceConcurrencyConflict(
                        "The canonical link already contains a newer Source Item version."
                    )
                revised = current.refresh_source_item_revision(
                    source_item.source_item_id,
                    at=at,
                )
            else:
                if current.version.value != target_version.value:
                    raise PersistenceConcurrencyConflict(
                        "The selected canonical target changed after the Stage B decision."
                    )
                revised = current.attach_source_item(source_item.source_item_id, at=at)

            if revised is not current:
                await transaction.opportunities.add_revision(
                    revised,
                    expected_previous_version=current.version.value,
                )
            await transaction.commit()
            return revised

    async def _extract_source_item_assertions(
        self,
        *,
        connector: SourceConnector,
        result: DiscoverSourceItemsResult,
        purpose: str,
    ) -> None:
        """Extract governed assertions for source adapters with a deterministic extractor."""
        extractor_types = {
            "edx-course-catalog-api-v1": EdXCourseCatalogMetadataExtractor,
            "grants-gov-api-v1": GrantsGovMetadataExtractor,
            "grants-watch-funding-api-v2": GrantsWatchMetadataExtractor,
            "the-stack-public-jobs-api-v1": TheStackMetadataExtractor,
            "world-bank-procurement-notice-api-v1": WorldBankProcurementMetadataExtractor,
            "ted-public-notices-search-api-v3": TedNoticesMetadataExtractor,
            "eu-funding-tenders-api-v1": EUFundingTendersMetadataExtractor,
            "rss-atom-feed-v1": RssOpportunityMetadataExtractor,
            "jobicy-public-jobs-api-v1": JobicyMetadataExtractor,
            "himalayas-remote-jobs-public-api-v1": HimalayasMetadataExtractor,
            "leboursier-catalogue-web-v1": LeBoursierMetadataExtractor,
            "opportunities-for-africans-rss-v1": OpportunitiesForAfricansMetadataExtractor,
            "jubajobs-jobs-rss-v1": JubaJobsMetadataExtractor,
            "jubajobs-tenders-rss-v1": JubaJobsMetadataExtractor,
            "jubajobs-opportunities-rss-v1": JubaJobsMetadataExtractor,
        }
        extractor_type = extractor_types.get(connector.connector_id)
        if extractor_type is None:
            return

        extractor = extractor_type()
        workflow = ExtractSourceItemAssertions(
            extractor=extractor,
            evaluate_source_usage=EvaluateSourceUsage(self._unit_of_work()),
            unit_of_work=SqlAlchemySourceAssertionUnitOfWork(self._session_factory),
        )
        projection = ProjectSourceItemOpportunity(
            source_assertion_unit_of_work=SqlAlchemySourceAssertionUnitOfWork(
                self._session_factory
            ),
            catalog_unit_of_work=self._unit_of_work(),
            analyzer_version=extractor.analyzer_version,
            prompt_version=extractor.prompt_version,
            schema_version=extractor.schema_version,
        )
        assertion_extractors = {
            connector_id: extractor_class()
            for connector_id, extractor_class in extractor_types.items()
        }
        for persisted in result.persisted_items:
            extraction = await workflow.execute(
                ExtractSourceItemAssertionsCommand(
                    source_item=persisted.source_item,
                    access_method=connector.access_method,
                    content_type=connector.content_type,
                    purpose=purpose,
                )
            )
            logger.info(
                "Completed source item assertion extraction.",
                extra={
                    "source_id": str(persisted.source_item.identity.source_id),
                    "source_item_id": str(persisted.source_item.source_item_id),
                    "source_item_version": persisted.source_item.version,
                    "analyzer_version": extraction.analyzer_version,
                    "field_assessment_count": len(extraction.assessments),
                    "assertion_batch_created": extraction.persisted,
                },
            )
            candidate_category: str | None = None
            if self._validation_engine_settings.enforced_category_keys:
                candidate_category = await projection.classify_candidate_category(
                    persisted.source_item
                )

            if not self._validation_engine_settings.enforces(candidate_category or ""):
                logger.info(
                    "Pre-canonical validation gate is disabled for this category; "
                    "continuing through the explicit legacy projection path.",
                    extra={
                        "source_id": str(persisted.source_item.identity.source_id),
                        "source_item_id": str(persisted.source_item.source_item_id),
                        "source_item_version": persisted.source_item.version,
                        "candidate_category": candidate_category,
                        "validation_gate": "DISABLED_FOR_CATEGORY",
                    },
                )
                projection_result = await projection.execute(
                    ProjectSourceItemOpportunityCommand(source_item=persisted.source_item)
                )
            else:
                assert candidate_category is not None
                validation_result = await EvaluateSourceItemValidation(
                    self._unit_of_work()
                ).execute(
                    EvaluateSourceItemValidationCommand(
                        source_item_id=persisted.source_item.source_item_id,
                        source_item_version=persisted.source_item.version,
                        candidate_category=candidate_category.casefold(),
                        context_key=self._validation_engine_settings.context_key,
                        analyzer_version=extractor.analyzer_version,
                        prompt_version=extractor.prompt_version,
                        schema_version=extractor.schema_version,
                    )
                )
                assessment = validation_result.assessment
                logger.info(
                    "Completed pre-canonical Source Item validation.",
                    extra={
                        "source_id": str(persisted.source_item.identity.source_id),
                        "source_item_id": str(persisted.source_item.source_item_id),
                        "source_item_version": persisted.source_item.version,
                        "candidate_category": assessment.candidate_category,
                        "validation_context": assessment.context_key,
                        "validation_status": assessment.status.value,
                        "validation_reason_codes": assessment.reasons,
                        "validation_assessment_id": str(assessment.assessment_id),
                        "validation_assessment_created": validation_result.created,
                    },
                )

                deduplication_result = await EvaluateSourceItemDeduplication(
                    self._unit_of_work(),
                    assertion_extractors=assertion_extractors,
                ).execute(
                    EvaluateSourceItemDeduplicationCommand(
                        source_item_id=persisted.source_item.source_item_id,
                        source_item_version=persisted.source_item.version,
                        validation_evaluation_key=assessment.evaluation_key,
                    )
                )
                decision = deduplication_result.decision
                logger.info(
                    "Completed pre-canonical Source Item deduplication decision.",
                    extra={
                        "source_id": str(persisted.source_item.identity.source_id),
                        "source_item_id": str(persisted.source_item.source_item_id),
                        "source_item_version": persisted.source_item.version,
                        "deduplication_outcome": decision.outcome.value,
                        "deduplication_reason_codes": decision.reasons,
                        "deduplication_decision_id": str(decision.decision_id),
                        "deduplication_decision_created": deduplication_result.created,
                        "selected_canonical_opportunity_id": (
                            str(decision.selected_opportunity_id)
                            if decision.selected_opportunity_id is not None
                            else None
                        ),
                    },
                )

                if decision.outcome is SourceItemDeduplicationOutcome.CREATE_NEW:
                    projection_result = await projection.execute(
                        ProjectSourceItemOpportunityCommand(source_item=persisted.source_item)
                    )
                elif decision.outcome is SourceItemDeduplicationOutcome.LINK_TO_EXISTING:
                    linked_opportunity = await self._link_source_item_to_canonical(
                        source_item=persisted.source_item,
                        decision=decision,
                    )
                    projection_result = ProjectSourceItemOpportunityResult(
                        outcome=OpportunityProjectionOutcome.UPDATED,
                        opportunity=linked_opportunity,
                        reason="source_item_linked_by_precanonical_deduplication",
                    )
                else:
                    logger.warning(
                        "Source Item was durably held before canonical projection.",
                        extra={
                            "source_id": str(persisted.source_item.identity.source_id),
                            "source_item_id": str(persisted.source_item.source_item_id),
                            "source_item_version": persisted.source_item.version,
                            "candidate_category": assessment.candidate_category,
                            "validation_status": assessment.status.value,
                            "deduplication_outcome": decision.outcome.value,
                            "deduplication_reason_codes": decision.reasons,
                            "canonical_projection_skipped": True,
                        },
                    )
                    # Both immutable decisions are persisted. Advancing the discovery cursor
                    # is safe; this durable review case must not trap the same page forever.
                    continue

            logger.info(
                "Completed canonical Opportunity Engine operation.",
                extra={
                    "source_id": str(persisted.source_item.identity.source_id),
                    "source_item_id": str(persisted.source_item.source_item_id),
                    "source_item_version": persisted.source_item.version,
                    "projection_outcome": projection_result.outcome.value,
                    "canonical_opportunity_id": (
                        str(projection_result.opportunity.opportunity_id)
                        if projection_result.opportunity is not None
                        else None
                    ),
                    "ambiguous_candidate_count": len(projection_result.candidates),
                    "projection_reason": projection_result.reason,
                },
            )
            evidence_change_result = await ProcessMatchResolutionEvidenceChanges(
                SqlAlchemyMatchingUnitOfWork(self._session_factory)
            ).execute(ProcessMatchResolutionEvidenceChangesCommand())
            if evidence_change_result.processed_event_count:
                logger.info(
                    "Processed source-evidence changes for autonomous identity resolution.",
                    extra={
                        "processed_event_count": evidence_change_result.processed_event_count,
                        "woken_case_count": evidence_change_result.woken_case_count,
                    },
                )
            if projection_result.opportunity is not None and projection_result.outcome in {
                OpportunityProjectionOutcome.CREATED,
                OpportunityProjectionOutcome.UPDATED,
                OpportunityProjectionOutcome.UNCHANGED,
            }:
                reevaluation_result = await ReevaluateReadyMatchResolutionCases(
                    matching_unit_of_work_factory=lambda: SqlAlchemyMatchingUnitOfWork(
                        self._session_factory
                    ),
                    catalog_unit_of_work_factory=self._unit_of_work,
                    evaluator_factory=lambda: EvaluateOpportunityMatchCandidate(
                        catalog_unit_of_work=self._unit_of_work(),
                        source_assertion_unit_of_work=SqlAlchemySourceAssertionUnitOfWork(
                            self._session_factory
                        ),
                        assertion_extractors={
                            "edx-course-catalog-api-v1": EdXCourseCatalogMetadataExtractor(),
                            "grants-gov-api-v1": GrantsGovMetadataExtractor(),
                            "grants-watch-funding-api-v2": GrantsWatchMetadataExtractor(),
                            "the-stack-public-jobs-api-v1": TheStackMetadataExtractor(),
                            "world-bank-procurement-notice-api-v1": (
                                WorldBankProcurementMetadataExtractor()
                            ),
                            "ted-public-notices-search-api-v3": TedNoticesMetadataExtractor(),
                            "eu-funding-tenders-api-v1": EUFundingTendersMetadataExtractor(),
                            "rss-atom-feed-v1": RssOpportunityMetadataExtractor(),
                            "jubajobs-jobs-rss-v1": JubaJobsMetadataExtractor(),
                            "jubajobs-tenders-rss-v1": JubaJobsMetadataExtractor(),
                            "jubajobs-opportunities-rss-v1": JubaJobsMetadataExtractor(),
                            "leboursier-catalogue-web-v1": LeBoursierMetadataExtractor(),
                            "himalayas-remote-jobs-public-api-v1": HimalayasMetadataExtractor(),
                            "opportunities-for-africans-rss-v1": (
                                OpportunitiesForAfricansMetadataExtractor()
                            ),
                        },
                    ),
                ).execute(ReevaluateReadyMatchResolutionCasesCommand(limit=50))
                if reevaluation_result.ready_case_count:
                    logger.info(
                        "Re-evaluated durable identity cases after source-evidence wakeups.",
                        extra={
                            "ready_case_count": reevaluation_result.ready_case_count,
                            "processed_case_count": reevaluation_result.processed_case_count,
                            "resolved_case_count": reevaluation_result.resolved_case_count,
                            "superseded_case_count": reevaluation_result.superseded_case_count,
                            "waiting_case_count": reevaluation_result.waiting_case_count,
                            "blocked_decision_count": reevaluation_result.blocked_decision_count,
                            "ambiguous_source_case_count": (
                                reevaluation_result.ambiguous_source_case_count
                            ),
                        },
                    )
                if (
                    projection_result.opportunity.application_url is not None
                    and persisted.source_item.provenance.connector_id
                    not in {
                        "himalayas-remote-jobs-public-api-v1",
                        "edx-course-catalog-api-v1",
                    }
                ):
                    await self.inspect_application_page(
                        opportunity_id=projection_result.opportunity.opportunity_id,
                        opportunity_version=projection_result.opportunity.version.value,
                        application_url=projection_result.opportunity.application_url,
                        discovery_source_id=persisted.source_item.identity.source_id,
                        source_item_id=persisted.source_item.source_item_id,
                    )
                candidate_result = await GenerateOpportunityMatchCandidates(
                    SqlAlchemyMatchingUnitOfWork(self._session_factory)
                ).execute(
                    GenerateOpportunityMatchCandidatesCommand(
                        source_item_id=persisted.source_item.source_item_id,
                        source_item_version=persisted.source_item.version,
                        source_opportunity=projection_result.opportunity,
                    )
                )
                logger.info(
                    "Completed opportunity match candidate retrieval.",
                    extra={
                        "source_item_id": str(persisted.source_item.source_item_id),
                        "source_item_version": persisted.source_item.version,
                        "source_opportunity_id": str(projection_result.opportunity.opportunity_id),
                        "candidate_count": len(candidate_result.candidates),
                        "created_candidate_count": candidate_result.created_count,
                        "already_recorded_candidate_count": (
                            candidate_result.already_recorded_count
                        ),
                    },
                )
                evaluator = EvaluateOpportunityMatchCandidate(
                    catalog_unit_of_work=self._unit_of_work(),
                    source_assertion_unit_of_work=SqlAlchemySourceAssertionUnitOfWork(
                        self._session_factory
                    ),
                    assertion_extractors={
                        "edx-course-catalog-api-v1": EdXCourseCatalogMetadataExtractor(),
                        "grants-gov-api-v1": GrantsGovMetadataExtractor(),
                        "grants-watch-funding-api-v2": GrantsWatchMetadataExtractor(),
                        "the-stack-public-jobs-api-v1": TheStackMetadataExtractor(),
                        "world-bank-procurement-notice-api-v1": (
                            WorldBankProcurementMetadataExtractor()
                        ),
                        "ted-public-notices-search-api-v3": TedNoticesMetadataExtractor(),
                        "eu-funding-tenders-api-v1": EUFundingTendersMetadataExtractor(),
                        "rss-atom-feed-v1": RssOpportunityMetadataExtractor(),
                        "leboursier-catalogue-web-v1": LeBoursierMetadataExtractor(),
                        "himalayas-remote-jobs-public-api-v1": HimalayasMetadataExtractor(),
                        "opportunities-for-africans-rss-v1": (
                            OpportunitiesForAfricansMetadataExtractor()
                        ),
                        "jubajobs-jobs-rss-v1": JubaJobsMetadataExtractor(),
                        "jubajobs-tenders-rss-v1": JubaJobsMetadataExtractor(),
                        "jubajobs-opportunities-rss-v1": JubaJobsMetadataExtractor(),
                    },
                )
                evaluated_counts = {
                    "decisive_same": 0,
                    "decisive_distinct": 0,
                    "internal_conflict": 0,
                    "uncertain": 0,
                    "insufficient_evidence": 0,
                    "stale_candidate": 0,
                    "evaluations_created": 0,
                    "evaluations_reused": 0,
                    "decisions_created": 0,
                    "decisions_reused": 0,
                    "decisions_blocked": 0,
                }
                for candidate in candidate_result.candidates:
                    evaluated_at = datetime.now(UTC)
                    evaluation = await evaluator.execute(
                        EvaluateOpportunityMatchCandidateCommand(
                            source_opportunity=projection_result.opportunity,
                            candidate=candidate,
                            evaluated_at=evaluated_at,
                        )
                    )
                    evaluated_counts[evaluation.status.value] += 1
                    recorded_evaluation = await RecordOpportunityMatchEvaluation(
                        SqlAlchemyMatchingUnitOfWork(self._session_factory)
                    ).execute(
                        RecordOpportunityMatchEvaluationCommand(
                            evaluation=evaluation,
                            evaluated_at=evaluated_at,
                        )
                    )
                    if recorded_evaluation.already_recorded:
                        evaluated_counts["evaluations_reused"] += 1
                    else:
                        evaluated_counts["evaluations_created"] += 1

                    suggested_outcome = evaluation.suggested_outcome
                    if suggested_outcome is None or suggested_outcome not in {
                        MatchOutcome.SAME_OPPORTUNITY,
                        MatchOutcome.DISTINCT_OPPORTUNITY,
                    }:
                        await SynchronizeOpportunityMatchResolutionCase(
                            SqlAlchemyMatchingUnitOfWork(self._session_factory)
                        ).execute(
                            SynchronizeOpportunityMatchResolutionCaseCommand(
                                evaluation=recorded_evaluation.evaluation,
                                occurred_at=evaluated_at,
                                closure_rationale=evaluation.rationale,
                            )
                        )
                        continue
                    try:
                        recorded = await RecordOpportunityMatchDecision(
                            SqlAlchemyMatchingUnitOfWork(self._session_factory)
                        ).execute(
                            RecordOpportunityMatchDecisionCommand(
                                opportunity_a_id=projection_result.opportunity.opportunity_id,
                                opportunity_b_id=candidate.opportunity_id,
                                outcome=suggested_outcome,
                                basis=evaluation.basis,
                                rationale=evaluation.rationale,
                                requested_by=(
                                    "grants-gov-identity-policy-v1"
                                    if connector.connector_id == "grants-watch-funding-api-v2"
                                    else "grants-gov-identity-policy-v1"
                                    if connector.connector_id == "grants-gov-api-v1"
                                    else "eu-funding-tenders-identity-policy-v1"
                                    if connector.connector_id == "eu-funding-tenders-api-v1"
                                    else "rss-opportunity-identity-policy-v1"
                                ),
                                authority=DecisionAuthority.DETERMINISTIC_POLICY,
                                decided_at=evaluated_at,
                                similarity_score=(
                                    float(candidate.retrieval_score)
                                    if candidate.retrieval_score is not None
                                    else None
                                ),
                            )
                        )
                    except InvariantViolation as error:
                        if error.code != "MATCH_BLOCKED_BY_CANNOT_LINK_CONSTRAINT":
                            raise
                        evaluated_counts["decisions_blocked"] += 1
                        logger.warning(
                            "Deterministic same-opportunity suggestion blocked by cannot-link.",
                            extra={
                                "opportunity_a_id": str(
                                    projection_result.opportunity.opportunity_id
                                ),
                                "opportunity_b_id": str(candidate.opportunity_id),
                            },
                        )
                        continue
                    if recorded.already_recorded:
                        evaluated_counts["decisions_reused"] += 1
                    else:
                        evaluated_counts["decisions_created"] += 1
                    await SynchronizeOpportunityMatchResolutionCase(
                        SqlAlchemyMatchingUnitOfWork(self._session_factory)
                    ).execute(
                        SynchronizeOpportunityMatchResolutionCaseCommand(
                            evaluation=recorded_evaluation.evaluation,
                            occurred_at=evaluated_at,
                            closure_rationale=evaluation.rationale,
                        )
                    )
                logger.info(
                    "Completed evidence-backed opportunity identity evaluation.",
                    extra={
                        "source_item_id": str(persisted.source_item.source_item_id),
                        "source_item_version": persisted.source_item.version,
                        "source_opportunity_id": str(projection_result.opportunity.opportunity_id),
                        **evaluated_counts,
                    },
                )

    async def _record_page_verification(
        self,
        *,
        opportunity_id: EntityId,
        opportunity_version: int,
        application_url: str,
        destination_host: str,
        operator_source_id: EntityId | None,
        page_source_item_id: EntityId | None = None,
        page_source_item_version: int | None = None,
        status: PageInspectionStatus,
        reason: str,
    ) -> None:
        """Persist one machine outcome while keeping successful observations unconfirmed."""
        await RecordOpportunityPageVerification(self._unit_of_work()).execute(
            RecordOpportunityPageVerificationCommand(
                opportunity_id=opportunity_id,
                opportunity_version=opportunity_version,
                requested_url=application_url,
                destination_host=destination_host,
                operator_source_id=operator_source_id,
                page_source_item_id=page_source_item_id,
                page_source_item_version=page_source_item_version,
                status=status,
                status_reason=reason,
            )
        )

    async def inspect_application_page(
        self,
        *,
        opportunity_id: EntityId,
        opportunity_version: int,
        application_url: str,
        discovery_source_id: EntityId,
        source_item_id: EntityId,
    ) -> None:
        """Inspect one page and persist success, ambiguity, denial or access failure."""
        try:
            host = urlsplit(application_url).hostname
        except ValueError:
            host = None
        if host is None:
            logger.info(
                "Skipped candidate page inspection because its URL has no valid host.",
                extra={"source_item_id": str(source_item_id)},
            )
            return

        try:
            normalized_host = normalize_approved_host(host)
        except InvalidValueObject:
            await self._record_page_verification(
                opportunity_id=opportunity_id,
                opportunity_version=opportunity_version,
                application_url=application_url,
                destination_host=host.casefold().rstrip("."),
                operator_source_id=None,
                status=PageInspectionStatus.BLOCKED,
                reason="DESTINATION_HOST_IS_NOT_AN_APPROVABLE_PUBLIC_DNS_NAME",
            )
            return

        async with self._unit_of_work() as transaction:
            matches = await transaction.source_authorizations.find_current_approved_by_host(
                normalized_host
            )
            await transaction.commit()

        # Never treat the discovery feed as the authority for a third-party destination.
        operators = tuple(
            revision
            for revision in matches
            if revision.authorization.source_id != discovery_source_id
        )
        if len(operators) != 1:
            reason = (
                "NO_APPROVED_OPERATOR_SOURCE"
                if not operators
                else "MULTIPLE_APPROVED_OPERATOR_SOURCES"
            )
            await self._record_page_verification(
                opportunity_id=opportunity_id,
                opportunity_version=opportunity_version,
                application_url=application_url,
                destination_host=normalized_host,
                operator_source_id=None,
                status=PageInspectionStatus.AMBIGUOUS,
                reason=reason,
            )
            logger.info(
                "Skipped candidate page inspection: operator authorization is absent or ambiguous.",
                extra={
                    "source_item_id": str(source_item_id),
                    "destination_host": normalized_host,
                    "matching_operator_count": len(operators),
                    "verification_status": PageInspectionStatus.AMBIGUOUS.value,
                },
            )
            return

        operator_source_id = operators[0].authorization.source_id
        inspector = inspect_official_opportunity_page.InspectOfficialOpportunityPage(
            unit_of_work=self._unit_of_work(),
            persist_source_item=PersistNormalizedSourceItem(self._unit_of_work()),
            fetcher_factory=lambda hosts: OfficialOpportunityPageFetcher(allowed_hosts=hosts),
        )
        try:
            result = await inspector.execute(
                InspectOfficialOpportunityPageCommand(
                    operator_source_id=operator_source_id,
                    page_url=application_url,
                    purpose=inspect_official_opportunity_page.OFFICIAL_PAGE_VERIFICATION_PURPOSE,
                )
            )
        except SourceUsageDenied as error:
            await self._record_page_verification(
                opportunity_id=opportunity_id,
                opportunity_version=opportunity_version,
                application_url=application_url,
                destination_host=normalized_host,
                operator_source_id=operator_source_id,
                status=PageInspectionStatus.BLOCKED,
                reason=error.reason.value,
            )
            logger.info(
                "Skipped candidate page inspection because current governance denied it.",
                extra={
                    "source_item_id": str(source_item_id),
                    "operator_source_id": str(operator_source_id),
                    "destination_host": normalized_host,
                    "denial_reason": error.reason.value,
                },
            )
            return
        except ValueError as error:
            await self._record_page_verification(
                opportunity_id=opportunity_id,
                opportunity_version=opportunity_version,
                application_url=application_url,
                destination_host=normalized_host,
                operator_source_id=operator_source_id,
                status=PageInspectionStatus.INACCESSIBLE,
                reason="PAGE_FETCH_FAILED",
            )
            logger.info(
                "Candidate page could not be inspected.",
                extra={
                    "source_item_id": str(source_item_id),
                    "operator_source_id": str(operator_source_id),
                    "destination_host": normalized_host,
                    "inspection_error": str(error),
                },
            )
            return

        await self._record_page_verification(
            opportunity_id=opportunity_id,
            opportunity_version=opportunity_version,
            application_url=application_url,
            destination_host=normalized_host,
            operator_source_id=operator_source_id,
            page_source_item_id=result.persisted_item.source_item.source_item_id,
            page_source_item_version=result.persisted_item.source_item.version,
            status=PageInspectionStatus.UNCONFIRMED,
            reason="FETCH_SUCCEEDED_REQUIRES_HUMAN_REVIEW",
        )
        logger.info(
            "Persisted authorized candidate page observation; human review is still required.",
            extra={
                "discovery_source_item_id": str(source_item_id),
                "operator_source_id": str(operator_source_id),
                "page_source_item_id": str(result.persisted_item.source_item.source_item_id),
                "page_source_item_version": result.persisted_item.source_item.version,
                "destination_host": normalized_host,
                "http_status": result.snapshot.status_code,
                "bytes_received": result.snapshot.bytes_received,
                "verification_status": PageInspectionStatus.UNCONFIRMED.value,
                "authenticity_certified": False,
            },
        )

    async def acquire_waiting_match_resolution_evidence(
        self,
        *,
        limit: int = 10,
        budget: MatchResolutionAcquisitionBudget | None = None,
    ) -> dict[str, int]:
        """Search permitted independent keyword sources for unresolved identity cases.

        A budget reservation is committed before the connector workflow starts. The
        latter performs the normal governance preflight, bounded fetch, source-item
        persistence and downstream assertion/projection pipeline. No arbitrary URL or
        source endpoint can enter this workflow through a case or task payload.
        """
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Evidence acquisition batch size must be between 1 and 100.")
        effective_budget = budget or MatchResolutionAcquisitionBudget()
        counters = {
            "waiting_cases": 0,
            "stale_cases_skipped": 0,
            "cases_with_new_results": 0,
            "attempts_reserved": 0,
            "completed": 0,
            "no_results": 0,
            "denied": 0,
            "transient_failures": 0,
            "permanent_failures": 0,
            "unsupported_connectors_skipped": 0,
        }

        async with SqlAlchemyMatchingUnitOfWork(self._session_factory) as transaction:
            cases = await transaction.match_resolution_cases.list_waiting_for_evidence(limit=limit)
            if cases:
                await transaction.match_resolution_cases.mark_acquisition_checked(
                    tuple(case.case_id for case in cases),
                    at=datetime.now(UTC),
                )
                await transaction.commit()
        counters["waiting_cases"] = len(cases)

        for case in cases:
            candidate = case.current_evaluation.candidate
            async with self._unit_of_work() as transaction:
                source_item = await transaction.source_items.get_current(candidate.source_item_id)
                opportunity = await transaction.opportunities.get_current(candidate.opportunity_id)
                linked_source_ids: set[EntityId] = set()
                if source_item is not None:
                    linked_source_ids.add(source_item.identity.source_id)
                if opportunity is not None:
                    for linked_item_id in opportunity.source_item_ids:
                        linked_item = await transaction.source_items.get_current(linked_item_id)
                        if linked_item is not None:
                            linked_source_ids.add(linked_item.identity.source_id)

            # Never search from a stale case snapshot or against a source already
            # represented in the canonical opportunity's provenance.
            if (
                source_item is None
                or opportunity is None
                or source_item.version != candidate.source_item_version
                or opportunity.version != candidate.opportunity_version
            ):
                counters["stale_cases_skipped"] += 1
                continue

            keyword = (opportunity.title or source_item.title or "").strip()[:500]
            if not keyword:
                counters["stale_cases_skipped"] += 1
                continue
            keyword_fingerprint = hashlib.sha256(keyword.encode("utf-8")).hexdigest()
            acquired_results = False

            for acquisition_source_id in self._registry.source_ids:
                if acquisition_source_id in linked_source_ids:
                    continue
                connector = self._registry.get(acquisition_source_id)
                if not connector.supports_keyword_discovery:
                    counters["unsupported_connectors_skipped"] += 1
                    continue

                reserved_at = datetime.now(UTC)
                async with SqlAlchemyMatchingUnitOfWork(self._session_factory) as transaction:
                    attempt = await (
                        transaction.match_resolution_acquisition_attempts.reserve_attempt(
                            case_id=case.case_id,
                            case_revision=case.revision,
                            source_id=acquisition_source_id,
                            connector_id=connector.connector_id,
                            keyword_fingerprint=keyword_fingerprint,
                            at=reserved_at,
                            budget=effective_budget,
                        )
                    )
                    # reserve_attempt may also close an expired worker lease even
                    # when it cannot reserve a new call (for example, during backoff).
                    # Commit every reservation transaction so that recovery is durable.
                    await transaction.commit()
                if attempt is None:
                    continue

                counters["attempts_reserved"] += 1
                outcome: MatchResolutionAcquisitionOutcome
                result_count = 0
                error_code: str | None = None
                retry_at = None
                try:
                    empty_pages_scanned = 0
                    while True:
                        discovery_result = await self.discover(
                            source_id=acquisition_source_id,
                            purpose=IDENTITY_RESOLUTION_EVIDENCE_ACQUISITION_PURPOSE,
                            job_id=new_entity_id(),
                            limit=IDENTITY_RESOLUTION_DISCOVERY_LIMIT,
                            keyword=keyword,
                            cursor_scope_id=case.case_id,
                        )
                        result_count += len(discovery_result.discovery.items)
                        if result_count:
                            outcome = MatchResolutionAcquisitionOutcome.COMPLETED
                            break

                        pagination = discovery_result.discovery.pagination
                        if pagination is None or pagination.next_start_record_num == 0:
                            outcome = MatchResolutionAcquisitionOutcome.NO_RESULTS
                            break

                        # A provider page can contain raw rows but no usable SourceItems
                        # (for example, malformed publication identifiers). Its durable
                        # cursor has advanced, so continue instead of terminally declaring
                        # that this source has no evidence for the case.
                        empty_pages_scanned += 1
                        if empty_pages_scanned >= IDENTITY_RESOLUTION_MAX_EMPTY_PAGES_PER_ATTEMPT:
                            outcome = MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE
                            error_code = "ACQUISITION_EMPTY_PAGE_LIMIT_REACHED"
                            retry_at = effective_budget.retry_at(
                                failed_attempt_number=attempt.attempt_number,
                                at=datetime.now(UTC),
                            )
                            logger.warning(
                                "Deferred identity-evidence acquisition after empty pages.",
                                extra={
                                    "case_id": str(case.case_id),
                                    "source_id": str(acquisition_source_id),
                                    "empty_pages_scanned": empty_pages_scanned,
                                    "retry_at": retry_at.isoformat()
                                    if retry_at is not None
                                    else None,
                                },
                            )
                            break
                except SourceUsageDenied as error:
                    error_code = _acquisition_usage_denial_error_code(
                        error.reason, error.operational_status
                    )
                    if _is_transient_acquisition_denial(error.reason, error.operational_status):
                        outcome = MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE
                        retry_at = effective_budget.retry_at(
                            failed_attempt_number=attempt.attempt_number,
                            at=datetime.now(UTC),
                        )
                    else:
                        outcome = MatchResolutionAcquisitionOutcome.DENIED
                except SourceConnectorFailure as error:
                    error_code = error.code
                    if _is_transient_acquisition_status(error.operational_status):
                        outcome = MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE
                        retry_at = effective_budget.retry_at(
                            failed_attempt_number=attempt.attempt_number,
                            at=datetime.now(UTC),
                        )
                    else:
                        outcome = MatchResolutionAcquisitionOutcome.PERMANENT_FAILURE
                except Exception as error:
                    error_context = {
                        "case_id": str(case.case_id),
                        "source_id": str(acquisition_source_id),
                        "connector_id": connector.connector_id,
                    }
                    if _is_transient_acquisition_workflow_error(error):
                        logger.exception(
                            "Temporary persistence failure during identity-evidence acquisition.",
                            extra=error_context,
                        )
                        outcome = MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE
                        error_code = "PERSISTENCE_TEMPORARILY_UNAVAILABLE"
                        retry_at = effective_budget.retry_at(
                            failed_attempt_number=attempt.attempt_number,
                            at=datetime.now(UTC),
                        )
                    else:
                        logger.exception(
                            "Unexpected failure during governed identity-evidence acquisition.",
                            extra=error_context,
                        )
                        outcome = MatchResolutionAcquisitionOutcome.PERMANENT_FAILURE
                        error_code = "ACQUISITION_WORKFLOW_FAILED"

                finished = attempt.finish(
                    outcome=outcome,
                    at=datetime.now(UTC),
                    result_count=result_count,
                    error_code=error_code,
                    retry_at=retry_at,
                )
                async with SqlAlchemyMatchingUnitOfWork(self._session_factory) as transaction:
                    await transaction.match_resolution_acquisition_attempts.finish_attempt(finished)
                    await transaction.commit()

                if outcome is MatchResolutionAcquisitionOutcome.COMPLETED:
                    counters["completed"] += 1
                    acquired_results = True
                    # The next reservation rechecks the case revision/status. If this
                    # source woke the case, no further connector call can be reserved.
                    continue
                if outcome is MatchResolutionAcquisitionOutcome.NO_RESULTS:
                    counters["no_results"] += 1
                elif outcome is MatchResolutionAcquisitionOutcome.DENIED:
                    counters["denied"] += 1
                elif outcome is MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE:
                    counters["transient_failures"] += 1
                else:
                    counters["permanent_failures"] += 1

            if acquired_results:
                counters["cases_with_new_results"] += 1
                logger.info(
                    "Complementary identity evidence was acquired for a waiting case.",
                    extra={"case_id": str(case.case_id)},
                )

        logger.info("Completed bounded identity-evidence acquisition pass.", extra=counters)
        return counters

    async def sync_jobicy_listing_statuses(self, source_id: EntityId) -> dict[str, int | str]:
        """Check stored Jobicy IDs in bounded batches and persist provider states.

        Only explicit closed and unknown responses are hidden from the active
        catalogue; an API failure never changes a previously stored status.
        The call requires the same approved DISCOVER scope as the public Jobs API.
        """
        connector = self._registry.get(source_id)
        if not isinstance(connector, JobicyApiConnector):
            raise ValueError("Jobicy status synchronization requires the Jobicy API connector.")

        decision = await EvaluateSourceUsage(self._unit_of_work()).execute(
            EvaluateSourceUsageCommand(
                source_id=source_id,
                access_method=connector.access_method,
                operation=SourceOperation.DISCOVER,
                content_type=connector.content_type,
                purpose="opportunity_discovery",
            )
        )
        if not decision.decision.allowed:
            assert decision.decision.denial_reason is not None
            raise SourceUsageDenied(
                str(source_id),
                decision.decision.denial_reason,
                decision.decision.operational_status,
            )

        totals: dict[str, int | str] = {
            "checked": 0,
            "active": 0,
            "closed": 0,
            "unknown": 0,
        }
        after_job_id: int | None = None
        page_size = 1_000
        while True:
            async with self._session_factory() as session:
                job_ids = await SqlAlchemyJobicyListingStatusRepository(
                    session
                ).list_external_job_ids(
                    source_id,
                    after_job_id=after_job_id,
                    limit=page_size,
                )
            if not job_ids:
                break
            after_job_id = job_ids[-1]

            for batch_start in range(0, len(job_ids), 100):
                batch = job_ids[batch_start : batch_start + 100]
                statuses = await connector.check_listing_status(batch)
                checked_at = datetime.now(UTC)
                async with self._session_factory() as session, session.begin():
                    await SqlAlchemyJobicyListingStatusRepository(session).record_statuses(
                        source_id,
                        statuses,
                        checked_at=checked_at,
                    )
                totals["checked"] = int(totals["checked"]) + len(statuses)
                for status in statuses.values():
                    totals[status.value] = int(totals[status.value]) + 1

            if len(job_ids) < page_size:
                break

        logger.info(
            "Completed Jobicy listing status synchronization.",
            extra={"source_id": str(source_id), **totals},
        )
        return {"status": "completed", "source_id": str(source_id), **totals}

    async def sync_himalayas_listing_statuses(self, source_id: EntityId) -> dict[str, int | str]:
        """Refresh stored Himalayas listings and persist provider-confirmed active/closed states."""
        connector = self._registry.get(source_id)
        if not isinstance(connector, HimalayasRemoteJobsApiConnector):
            raise ValueError(
                "Himalayas status synchronization requires the Himalayas API connector."
            )

        decision = await EvaluateSourceUsage(self._unit_of_work()).execute(
            EvaluateSourceUsageCommand(
                source_id=source_id,
                access_method=connector.access_method,
                operation=SourceOperation.DISCOVER,
                content_type=connector.content_type,
                purpose="opportunity_discovery",
            )
        )
        if not decision.decision.allowed:
            assert decision.decision.denial_reason is not None
            raise SourceUsageDenied(
                str(source_id),
                decision.decision.denial_reason,
                decision.decision.operational_status,
            )

        stale_before = datetime.now(UTC) - timedelta(hours=24)
        async with self._session_factory() as session:
            external_ids = await SqlAlchemyHimalayasListingStatusRepository(
                session
            ).list_external_job_ids(
                source_id,
                stale_before=stale_before,
                limit=20,
            )

        statuses = await connector.check_listing_status(external_ids) if external_ids else {}
        checked_at = datetime.now(UTC)
        if statuses:
            async with self._session_factory() as session, session.begin():
                await SqlAlchemyHimalayasListingStatusRepository(session).record_statuses(
                    source_id,
                    statuses,
                    checked_at=checked_at,
                )
        totals: dict[str, int | str] = {
            "checked": len(statuses),
            "active": sum(status.value == "active" for status in statuses.values()),
            "closed": sum(status.value == "closed" for status in statuses.values()),
        }

        logger.info(
            "Completed Himalayas listing status synchronization.",
            extra={"source_id": str(source_id), **totals},
        )
        return {"status": "completed", "source_id": str(source_id), **totals}

    async def check_health(self, source_id: EntityId) -> CheckSourceConnectorHealthResult:
        """Run a governance-preflighted health probe for one configured source."""
        unit_of_work = self._unit_of_work()
        workflow = CheckSourceConnectorHealth(
            self._registry,
            EvaluateSourceUsage(unit_of_work),
            RecordSourceOperationalStatus(unit_of_work),
        )
        return await workflow.execute(CheckSourceConnectorHealthCommand(source_id))

    async def discover(
        self,
        *,
        source_id: EntityId,
        purpose: str,
        job_id: EntityId,
        limit: int,
        keyword: str | None = None,
        query_id: EntityId | None = None,
        cursor_scope_id: EntityId | None = None,
    ) -> DiscoverSourceItemsResult:
        """Resume a governed discovery page and persist cursor progress after ingestion."""
        connector = self._registry.get(source_id)
        request = ConnectorDiscoveryRequest(
            query_id=query_id,
            job_id=job_id,
            limit=limit,
            keyword=keyword,
            cursor_scope_id=cursor_scope_id,
        )
        cursor_key = connector.discovery_cursor_key(request)
        start_record_num = 0
        previous_page_fingerprint: str | None = None
        cursor_token: str | None = None

        if cursor_key is not None:
            async with self._unit_of_work() as transaction:
                cursor = await transaction.source_discovery_cursors.get_current(
                    source_id, cursor_key
                )
            if cursor is not None:
                start_record_num = cursor.next_start_record_num
                cursor_token = cursor.next_cursor_token
                if start_record_num > 0 or cursor_token is not None:
                    previous_page_fingerprint = cursor.last_page_fingerprint

        workflow_uow = self._unit_of_work()
        workflow = DiscoverSourceItems(
            self._registry,
            EvaluateSourceUsage(workflow_uow),
            RecordSourceOperationalStatus(workflow_uow),
            PersistNormalizedSourceItem(workflow_uow),
        )
        result = await workflow.execute(
            DiscoverSourceItemsCommand(
                source_id=source_id,
                purpose=purpose,
                query_id=query_id,
                job_id=job_id,
                limit=limit,
                keyword=keyword,
                start_record_num=start_record_num,
                previous_page_fingerprint=previous_page_fingerprint,
                cursor_token=cursor_token,
                cursor_scope_id=cursor_scope_id,
            )
        )

        # The discovery cursor advances only after all governed post-ingestion
        # processing succeeds, so a retry cannot skip publications.
        await self._extract_source_item_assertions(
            connector=connector,
            result=result,
            purpose=purpose,
        )

        pagination = result.discovery.pagination
        if pagination is not None:
            if cursor_key is None or pagination.query_fingerprint != cursor_key:
                raise RuntimeError(
                    "Connector returned pagination for an unexpected discovery query."
                )
            next_cursor = SourceDiscoveryCursor(
                source_id=source_id,
                query_fingerprint=pagination.query_fingerprint,
                next_start_record_num=pagination.next_start_record_num,
                total_results=pagination.total_results,
                last_page_start_record_num=pagination.page_start_record_num,
                last_page_size=pagination.page_size,
                last_page_fingerprint=pagination.page_fingerprint,
                updated_at=datetime.now(UTC),
                next_cursor_token=pagination.next_cursor_token,
            )
            async with self._unit_of_work() as transaction:
                try:
                    await transaction.source_discovery_cursors.advance(
                        next_cursor,
                        expected_start_record_num=pagination.expected_start_record_num,
                        expected_cursor_token=pagination.expected_cursor_token,
                    )
                except PersistenceConcurrencyConflict:
                    logger.warning(
                        "Source page was persisted, but another task advanced its cursor.",
                        extra={
                            "source_id": str(source_id),
                            "query_fingerprint": cursor_key,
                            "expected_start_record_num": pagination.expected_start_record_num,
                        },
                    )
                else:
                    await transaction.commit()
                    logger.info(
                        "Advanced source discovery cursor.",
                        extra={
                            "source_id": str(source_id),
                            "query_fingerprint": cursor_key,
                            "page_start_record_num": pagination.page_start_record_num,
                            "page_size": pagination.page_size,
                            "total_results": pagination.total_results,
                            "next_start_record_num": pagination.next_start_record_num,
                        },
                    )
        return result


__all__ = ["SourceConnectorTaskService"]
