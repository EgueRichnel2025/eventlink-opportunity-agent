"""Compose governed source connector workflows for background task execution."""

import logging
from datetime import UTC, datetime
from urllib.parse import urlsplit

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
)
from opportunity_agent.application.contracts.results.source_connector_results import (
    CheckSourceConnectorHealthResult,
    DiscoverSourceItemsResult,
)
from opportunity_agent.application.contracts.source_discovery_cursor import SourceDiscoveryCursor
from opportunity_agent.application.errors import SourceUsageDenied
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
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.opportunities.entities.page_verification import PageInspectionStatus
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects import normalize_approved_host
from opportunity_agent.integrations.grants_gov_metadata_extractor import (
    GrantsGovMetadataExtractor,
)
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
)
from opportunity_agent.integrations.rss_opportunity_metadata_extractor import (
    RssOpportunityMetadataExtractor,
)
from opportunity_agent.persistence.errors import PersistenceConcurrencyConflict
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


class SourceConnectorTaskService:
    """Build one short-lived application workflow per queued source task."""

    def __init__(
        self,
        registry: SourceConnectorRegistry,
        session_factory: async_sessionmaker[AsyncSession],
    ) -> None:
        self._registry = registry
        self._session_factory = session_factory

    def _unit_of_work(self) -> SqlAlchemyCatalogUnitOfWork:
        return SqlAlchemyCatalogUnitOfWork(self._session_factory)

    async def _extract_source_item_assertions(
        self,
        *,
        connector: SourceConnector,
        result: DiscoverSourceItemsResult,
        purpose: str,
    ) -> None:
        """Extract governed assertions for source adapters with a deterministic extractor."""
        extractor_types = {
            "grants-gov-api-v1": GrantsGovMetadataExtractor,
            "rss-atom-feed-v1": RssOpportunityMetadataExtractor,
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
            projection_result = await projection.execute(
                ProjectSourceItemOpportunityCommand(source_item=persisted.source_item)
            )
            logger.info(
                "Completed canonical opportunity projection.",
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
                            "grants-gov-api-v1": GrantsGovMetadataExtractor(),
                            "rss-atom-feed-v1": RssOpportunityMetadataExtractor(),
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
                if projection_result.opportunity.application_url is not None:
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
                        "grants-gov-api-v1": GrantsGovMetadataExtractor(),
                        "rss-atom-feed-v1": RssOpportunityMetadataExtractor(),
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
                                    if connector.connector_id == "grants-gov-api-v1"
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
    ) -> DiscoverSourceItemsResult:
        """Resume a governed discovery page and persist cursor progress after ingestion."""
        connector = self._registry.get(source_id)
        request = ConnectorDiscoveryRequest(
            query_id=None,
            job_id=job_id,
            limit=limit,
            keyword=keyword,
        )
        cursor_key = connector.discovery_cursor_key(request)
        start_record_num = 0
        previous_page_fingerprint: str | None = None

        if cursor_key is not None:
            async with self._unit_of_work() as transaction:
                cursor = await transaction.source_discovery_cursors.get_current(
                    source_id, cursor_key
                )
            if cursor is not None:
                start_record_num = cursor.next_start_record_num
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
                job_id=job_id,
                limit=limit,
                keyword=keyword,
                start_record_num=start_record_num,
                previous_page_fingerprint=previous_page_fingerprint,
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
            )
            async with self._unit_of_work() as transaction:
                try:
                    await transaction.source_discovery_cursors.advance(
                        next_cursor,
                        expected_start_record_num=pagination.expected_start_record_num,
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
