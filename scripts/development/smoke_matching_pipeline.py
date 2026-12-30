"""Exercise candidate retrieval, evidence wake-up and a decisive case transition."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.engine import make_url

from opportunity_agent.application.contracts.commands import (
    EvaluateOpportunityMatchCandidateCommand,
    GenerateOpportunityMatchCandidatesCommand,
    ProcessMatchResolutionEvidenceChangesCommand,
    RecordOpportunityMatchEvaluationCommand,
    ReevaluateReadyMatchResolutionCasesCommand,
    SynchronizeOpportunityMatchResolutionCaseCommand,
)
from opportunity_agent.application.contracts.queries.get_match_resolution_case_detail import (
    GetMatchResolutionCaseDetailQuery,
)
from opportunity_agent.application.contracts.results.opportunity_match_evaluation_results import (
    OpportunityMatchEvaluationStatus,
)
from opportunity_agent.application.contracts.security.authenticated_actor import AuthenticatedActor
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.source_item_matching import (
    EvaluateOpportunityMatchCandidate,
    GenerateOpportunityMatchCandidates,
    GetMatchResolutionCaseDetail,
    ProcessMatchResolutionEvidenceChanges,
    RecordOpportunityMatchEvaluation,
    ReevaluateReadyMatchResolutionCases,
    SynchronizeOpportunityMatchResolutionCase,
)
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.shared.value_objects.language_code import LanguageCode
from opportunity_agent.domain.source_items.entities.source_item import (
    CompletenessAssessment,
    SourceItem,
)
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.grants_gov_metadata_extractor import (
    GrantsGovMetadataExtractor,
)
from opportunity_agent.integrations.rss_opportunity_metadata_extractor import (
    RssOpportunityMetadataExtractor,
)
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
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

_TITLE = "Synthetic Opportunity Identity Lifecycle Integration Test 2027"


def _source_item(
    source_id: EntityId,
    external_id: str,
    identifier: str,
    at: datetime,
) -> SourceItem:
    """Build a minimal Grants.gov-shaped publication without making network requests."""
    url = f"https://grants.gov/synthetic/{external_id}"
    metadata = {
        "opportunity_number": identifier,
        "agency_name": "Synthetic Integration Agency",
        "opportunity_status": "posted",
    }
    identity = SourceIdentity(
        source_id=source_id,
        external_item_id=external_id,
        canonical_url=url,
    )
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id="grants-gov-api-v1",
        original_url=url,
        retrieved_at=at,
    )
    fingerprint = hashlib.sha256(f"{external_id}:{identifier}".encode()).hexdigest()
    return SourceItem(
        source_item_id=new_entity_id(),
        identity=identity,
        provenance=provenance,
        content_fingerprint=fingerprint,
        retrieved_at=at,
        version=1,
        title=_TITLE,
        snippet=json.dumps(metadata, sort_keys=True),
        normalized_text=f"{_TITLE} {identifier}",
        author_label="Synthetic Integration Agency",
        content_type="application/json",
        language=LanguageCode("en"),
        completeness=CompletenessAssessment(),
    )


async def _persist_assertions(
    session_factory,
    *,
    source_item: SourceItem,
    extractor: GrantsGovMetadataExtractor,
    at: datetime,
) -> None:
    assessments = extractor.extract(source_item, extracted_at=at)
    async with SqlAlchemySourceAssertionUnitOfWork(session_factory) as transaction:
        inserted = await transaction.source_assertions.add_assessments(
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            analyzer_version=extractor.analyzer_version,
            prompt_version=extractor.prompt_version,
            schema_version=extractor.schema_version,
            assessed_at=at,
            assessments=assessments,
        )
        if not inserted:
            raise RuntimeError("The synthetic source assertions unexpectedly already existed.")
        await transaction.commit()


async def _verify_case_assertion_trace(
    session_factory,
    *,
    case_id: EntityId,
    expected_source_versions: dict[EntityId, int],
    at: datetime,
) -> tuple[int, int]:
    """Read the assembled case detail and verify each trace resolves to its exact source version."""
    issuer = "https://smoke.identity.example.test"
    subject = "matching-smoke-owner"
    actor = AuthenticatedActor(
        issuer=issuer,
        subject=subject,
        authenticated_at=at,
        authentication_method="isolated-postgres-smoke",
    )
    result = await GetMatchResolutionCaseDetail(
        SqlAlchemyMatchingUnitOfWork(session_factory),
        ProjectOwnerSourceGovernanceAuthorizer(issuer, subject),
    ).execute(
        GetMatchResolutionCaseDetailQuery(case_id=case_id, history_limit=100),
        actor=actor,
    )
    if result.case is None or len(result.revisions) != result.total_revision_count:
        raise RuntimeError("The case detail reader did not return the complete smoke history.")

    assertion_count = 0
    evaluations_and_traces = [
        (
            result.case.current_evaluation,
            result.current_assertions,
            result.current_field_assessments,
        ),
        *zip(
            result.revision_evaluations,
            result.revision_assertions,
            result.revision_field_assessments,
            strict=True,
        ),
    ]
    for evaluation, trace_items, field_assessment_items in evaluations_and_traces:
        expected_ids = {
            assertion_id for basis in evaluation.basis for assertion_id in basis.assertion_ids
        }
        actual_ids = {item.assertion.assertion_id for item in trace_items}
        if actual_ids != expected_ids:
            raise RuntimeError(
                "The case trace assertion IDs do not match the referenced evaluation basis."
            )

        expected_batches = {
            (
                item.assertion.source_item_id,
                item.assertion.source_item_version,
                item.assertion.analyzer_version,
                item.assertion.prompt_version,
                item.assertion.schema_version,
            )
            for item in trace_items
        }
        actual_batches = {
            (
                item.field_assessment.source_item_id,
                item.field_assessment.source_item_version,
                item.field_assessment.analyzer_version,
                item.field_assessment.prompt_version,
                item.field_assessment.schema_version,
            )
            for item in field_assessment_items
        }
        if actual_batches != expected_batches:
            raise RuntimeError(
                "The field assessment trace does not match the exact assertion extraction batches."
            )

        for detail in trace_items:
            assertion = detail.assertion
            source_item = detail.source_item
            expected_version = expected_source_versions.get(assertion.source_item_id)
            if (
                expected_version is None
                or assertion.source_item_version != expected_version
                or source_item.version != expected_version
                or source_item.source_item_id != assertion.source_item_id
                or source_item.title != _TITLE
                or source_item.provenance.connector_id != "grants-gov-api-v1"
                or not source_item.provenance.original_url.startswith(
                    "https://grants.gov/synthetic/"
                )
                or not source_item.content_fingerprint
                or not assertion.evidence
            ):
                raise RuntimeError(
                    "An assertion trace does not resolve to its exact immutable publication."
                )
            for evidence in assertion.evidence:
                if (
                    evidence.source_item_id != assertion.source_item_id
                    or evidence.source_item_version != assertion.source_item_version
                    or not evidence.locator.locator
                    or not evidence.observed_value
                ):
                    raise RuntimeError(
                        "An evidence observation does not match its assertion source version."
                    )

        for detail in field_assessment_items:
            field_assessment = detail.field_assessment
            outcome = field_assessment.assessment
            source_item = detail.source_item
            expected_version = expected_source_versions.get(field_assessment.source_item_id)
            if (
                expected_version is None
                or field_assessment.source_item_version != expected_version
                or source_item.source_item_id != field_assessment.source_item_id
                or source_item.version != expected_version
            ):
                raise RuntimeError(
                    "A field assessment does not resolve to its exact immutable publication."
                )
            if outcome.status.value == "missing" and (
                outcome.assertions or not outcome.reason
            ):
                raise RuntimeError("A missing field assessment lost its explicit reason.")
            if outcome.status.value == "conflicting" and len(
                {assertion.value for assertion in outcome.assertions}
            ) < 2:
                raise RuntimeError("A conflicting field assessment lost its distinct values.")
            for assertion in outcome.assertions:
                if (
                    assertion.source_item_id != field_assessment.source_item_id
                    or assertion.source_item_version != field_assessment.source_item_version
                    or assertion.analyzer_version != field_assessment.analyzer_version
                    or assertion.prompt_version != field_assessment.prompt_version
                    or assertion.schema_version != field_assessment.schema_version
                    or assertion.field_path != outcome.field_path
                ):
                    raise RuntimeError(
                        "A field outcome contains an assertion from a different extraction batch."
                    )
        assertion_count += len(trace_items)
    return (
        len(result.current_assertions),
        assertion_count,
        len(result.current_field_assessments),
        sum(len(items) for items in result.revision_field_assessments),
    )


async def _run(database_url: str) -> None:
    url = make_url(database_url)
    database_name = url.database
    active_database_name = os.environ.get("EVENTLINK_ACTIVE_DATABASE_NAME")
    if not database_name or not database_name.lower().endswith("_test"):
        raise RuntimeError(
            "The matching smoke test requires a disposable PostgreSQL database ending in _test."
        )
    if not active_database_name or database_name == active_database_name:
        raise RuntimeError(
            "The matching smoke test must target a database distinct from the active database."
        )
    if os.environ.get("EVENTLINK_SMOKE_MUTATING") != "1":
        raise RuntimeError("Set EVENTLINK_SMOKE_MUTATING=1 only for the disposable test database.")

    engine = create_postgres_async_engine(url)
    session_factory = create_async_session_factory(engine)
    at = datetime.now(UTC) - timedelta(seconds=10)
    try:
        async with engine.connect() as connection:
            revision = await connection.execute(text("SELECT version_num FROM alembic_version"))
            if revision.scalar_one_or_none() != "0020_match_resolution_acquisition_rotation":
                raise RuntimeError(
                    "The disposable matching database must be migrated to revision 0020."
                )

        source_id = new_entity_id()
        source_item = _source_item(source_id, "synthetic-r01", "SYNTHETIC-R01-2027", at)
        target_item = _source_item(source_id, "synthetic-r02", "SYNTHETIC-R02-2027", at)
        source_opportunity = CanonicalOpportunity.create(
            title=_TITLE,
            category="RESEARCH_GRANT",
            source_item_ids=frozenset({source_item.source_item_id}),
            organizer="Synthetic Integration Agency",
            at=at,
        )
        target_opportunity = CanonicalOpportunity.create(
            title=_TITLE,
            category="RESEARCH_GRANT",
            source_item_ids=frozenset({target_item.source_item_id}),
            organizer="Synthetic Integration Agency",
            at=at,
        )

        async with SqlAlchemyCatalogUnitOfWork(session_factory) as transaction:
            await transaction.source_items.add_initial(source_item)
            await transaction.source_items.add_initial(target_item)
            await transaction.opportunities.add_initial(source_opportunity)
            await transaction.opportunities.add_initial(target_opportunity)
            await transaction.commit()

        generated = await GenerateOpportunityMatchCandidates(
            SqlAlchemyMatchingUnitOfWork(session_factory)
        ).execute(
            GenerateOpportunityMatchCandidatesCommand(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                source_opportunity=source_opportunity,
                retrieved_at=at,
                limit=100,
            )
        )
        candidate = next(
            (
                item
                for item in generated.candidates
                if item.opportunity_id == target_opportunity.opportunity_id
            ),
            None,
        )
        if candidate is None:
            raise RuntimeError(
                "Candidate retrieval did not discover the synthetic target opportunity."
            )

        async with SqlAlchemyCatalogUnitOfWork(session_factory) as transaction:
            current_source = await transaction.opportunities.get_current(
                source_opportunity.opportunity_id
            )
        if current_source is None:
            raise RuntimeError("The source canonical opportunity could not be reloaded.")

        evaluator = EvaluateOpportunityMatchCandidate(
            catalog_unit_of_work=SqlAlchemyCatalogUnitOfWork(session_factory),
            source_assertion_unit_of_work=SqlAlchemySourceAssertionUnitOfWork(session_factory),
            assertion_extractors={
                "grants-gov-api-v1": GrantsGovMetadataExtractor(),
                "rss-atom-feed-v1": RssOpportunityMetadataExtractor(),
            },
        )

        # First pass has no persisted assertions: retrieval similarity is not evidence.
        initial_result = await evaluator.execute(
            EvaluateOpportunityMatchCandidateCommand(
                source_opportunity=current_source,
                candidate=candidate,
                evaluated_at=at,
            )
        )
        if initial_result.status is not OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE:
            raise RuntimeError(
                "The first evaluation must remain unresolved without persisted assertions."
            )
        initial_record = await RecordOpportunityMatchEvaluation(
            SqlAlchemyMatchingUnitOfWork(session_factory)
        ).execute(
            RecordOpportunityMatchEvaluationCommand(
                evaluation=initial_result,
                evaluated_at=at,
            )
        )
        opened = await SynchronizeOpportunityMatchResolutionCase(
            SqlAlchemyMatchingUnitOfWork(session_factory)
        ).execute(
            SynchronizeOpportunityMatchResolutionCaseCommand(
                evaluation=initial_record.evaluation,
                occurred_at=at,
            )
        )
        if opened.case is None or opened.case.status.value != "waiting_for_evidence":
            raise RuntimeError("The insufficient-evidence evaluation did not open a waiting case.")
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            initial_open_cases = await transaction.match_resolution_cases.list_open_for_review(
                limit=10
            )
            initial_open_count = await transaction.match_resolution_cases.count_open_for_review()
        if (
            len(initial_open_cases) != 1
            or initial_open_cases[0].case_id != opened.case.case_id
            or initial_open_cases[0].status.value != "waiting_for_evidence"
            or initial_open_count != 1
        ):
            raise RuntimeError("The open queue did not expose the initial WAITING case.")
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            initial_detail_case = await transaction.match_resolution_cases.get_by_id(
                opened.case.case_id
            )
            initial_history = await transaction.match_resolution_cases.list_revisions(
                opened.case.case_id,
                limit=100,
            )
            initial_history_count = await transaction.match_resolution_cases.count_revisions(
                opened.case.case_id
            )
            initial_history_evaluations = await transaction.match_evaluations.get_many_by_ids(
                tuple(item.evaluation_id for item in initial_history)
            )
            initial_attempts = (
                await transaction.match_resolution_acquisition_attempts.list_for_case(
                    opened.case.case_id
                )
            )
        if (
            initial_detail_case is None
            or initial_detail_case.status.value != "waiting_for_evidence"
            or [item.event_type.value for item in initial_history] != ["opened"]
            or initial_history_count != initial_detail_case.revision
            or initial_history_count != 1
            or len(initial_history_evaluations) != len(initial_history)
            or initial_history_evaluations[0].evaluation_id != initial_history[0].evaluation_id
            or initial_history_evaluations[0].status.value != "insufficient_evidence"
            or initial_attempts
        ):
            raise RuntimeError("The initial case detail or audit history is inconsistent.")

        # Persist newer source-versioned assertions, then consume the evidence outbox.
        extractor = GrantsGovMetadataExtractor()
        evidence_at = at + timedelta(seconds=1)
        await _persist_assertions(
            session_factory,
            source_item=source_item,
            extractor=extractor,
            at=evidence_at,
        )
        await _persist_assertions(
            session_factory,
            source_item=target_item,
            extractor=extractor,
            at=evidence_at,
        )
        evidence_changes = await ProcessMatchResolutionEvidenceChanges(
            SqlAlchemyMatchingUnitOfWork(session_factory)
        ).execute(
            ProcessMatchResolutionEvidenceChangesCommand(
                limit=10,
                processed_at=at + timedelta(seconds=2),
            )
        )
        if evidence_changes.processed_event_count != 2 or evidence_changes.woken_case_count != 2:
            raise RuntimeError(
                "The assertion outbox did not process both events and wake the shared case twice: "
                f"{evidence_changes}."
            )

        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            ready_cases = await transaction.match_resolution_cases.list_ready_for_reevaluation(
                limit=10
            )
            ready_open_cases = await transaction.match_resolution_cases.list_open_for_review(
                limit=10
            )
            ready_open_count = await transaction.match_resolution_cases.count_open_for_review()
        if (
            len(ready_cases) != 1
            or ready_cases[0].case_id != opened.case.case_id
            or len(ready_open_cases) != 1
            or ready_open_cases[0].case_id != opened.case.case_id
            or ready_open_cases[0].status.value != "ready_for_reevaluation"
            or ready_open_count != 1
        ):
            raise RuntimeError(
                "The evidence outbox did not expose the expected READY case in the open queue."
            )
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            ready_detail_case = await transaction.match_resolution_cases.get_by_id(
                opened.case.case_id
            )
            ready_history = await transaction.match_resolution_cases.list_revisions(
                opened.case.case_id,
                limit=100,
            )
            ready_history_count = await transaction.match_resolution_cases.count_revisions(
                opened.case.case_id
            )
            ready_history_evaluations = await transaction.match_evaluations.get_many_by_ids(
                tuple(item.evaluation_id for item in ready_history)
            )
        if (
            ready_detail_case is None
            or ready_detail_case.status.value != "ready_for_reevaluation"
            or [item.event_type.value for item in ready_history]
            != ["opened", "evidence_changed", "evidence_changed"]
            or ready_history_count != ready_detail_case.revision
            or ready_history_count != 3
            or len(ready_history_evaluations) != len(ready_history)
            or any(
                evaluation.evaluation_id != revision.evaluation_id
                for revision, evaluation in zip(
                    ready_history,
                    ready_history_evaluations,
                    strict=True,
                )
            )
            or any(
                evaluation.status.value != "insufficient_evidence"
                for evaluation in ready_history_evaluations
            )
        ):
            raise RuntimeError(
                "The READY case detail did not preserve its complete historical evaluations."
            )

        def build_evaluator() -> EvaluateOpportunityMatchCandidate:
            return EvaluateOpportunityMatchCandidate(
                catalog_unit_of_work=SqlAlchemyCatalogUnitOfWork(session_factory),
                source_assertion_unit_of_work=SqlAlchemySourceAssertionUnitOfWork(session_factory),
                assertion_extractors={
                    "grants-gov-api-v1": GrantsGovMetadataExtractor(),
                    "rss-atom-feed-v1": RssOpportunityMetadataExtractor(),
                },
            )

        reevaluation = await ReevaluateReadyMatchResolutionCases(
            matching_unit_of_work_factory=lambda: SqlAlchemyMatchingUnitOfWork(session_factory),
            catalog_unit_of_work_factory=lambda: SqlAlchemyCatalogUnitOfWork(session_factory),
            evaluator_factory=build_evaluator,
        ).execute(ReevaluateReadyMatchResolutionCasesCommand(limit=10))
        if (
            reevaluation.ready_case_count != 1
            or reevaluation.processed_case_count != 1
            or reevaluation.resolved_case_count != 1
            or reevaluation.superseded_case_count != 0
            or reevaluation.waiting_case_count != 0
            or reevaluation.blocked_decision_count != 0
            or reevaluation.ambiguous_source_case_count != 0
        ):
            raise RuntimeError(
                f"The READY-case worker did not resolve exactly one case: {reevaluation}."
            )
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            resolved_open_cases = await transaction.match_resolution_cases.list_open_for_review(
                limit=10
            )
            resolved_open_count = await transaction.match_resolution_cases.count_open_for_review()
        if resolved_open_cases or resolved_open_count != 0:
            raise RuntimeError("The resolved case remained visible in the open queue.")
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            resolved_detail_case = await transaction.match_resolution_cases.get_by_id(
                opened.case.case_id
            )
            resolved_history = await transaction.match_resolution_cases.list_revisions(
                opened.case.case_id,
                limit=100,
            )
            resolved_history_count = await transaction.match_resolution_cases.count_revisions(
                opened.case.case_id
            )
            resolved_history_evaluations = await transaction.match_evaluations.get_many_by_ids(
                tuple(item.evaluation_id for item in resolved_history)
            )
        if (
            resolved_detail_case is None
            or resolved_detail_case.status.value != "resolved"
            or [item.event_type.value for item in resolved_history]
            != ["opened", "evidence_changed", "evidence_changed", "resolved"]
            or resolved_history_count != resolved_detail_case.revision
            or resolved_history_count != 4
            or len(resolved_history_evaluations) != len(resolved_history)
            or any(
                evaluation.evaluation_id != revision.evaluation_id
                for revision, evaluation in zip(
                    resolved_history,
                    resolved_history_evaluations,
                    strict=True,
                )
            )
            or resolved_history_evaluations[-1].status.value != "decisive_distinct"
            or resolved_history_evaluations[-1] != resolved_detail_case.current_evaluation
        ):
            raise RuntimeError(
                "The resolved case detail did not preserve its complete historical evaluations."
            )

        (
            resolved_current_trace_count,
            resolved_history_trace_count,
            resolved_current_field_assessment_count,
            resolved_history_field_assessment_count,
        ) = await _verify_case_assertion_trace(
            session_factory,
            case_id=opened.case.case_id,
            expected_source_versions={
                source_item.source_item_id: source_item.version,
                target_item.source_item_id: target_item.version,
            },
            at=datetime.now(UTC),
        )

        async with engine.connect() as connection:
            verification = (
                await connection.execute(
                    text(
                        """
                        SELECT
                            (SELECT count(*) FROM match_candidates
                             WHERE source_item_id = :source_item_id
                               AND source_item_version = :source_item_version
                               AND opportunity_id = :target_opportunity_id
                               AND opportunity_version = :target_opportunity_version)
                                AS candidates,
                            (SELECT count(*) FROM opportunity_match_evaluations
                             WHERE source_item_id = :source_item_id
                               AND source_item_version = :source_item_version
                               AND opportunity_id = :target_opportunity_id
                               AND opportunity_version = :target_opportunity_version)
                                AS evaluations,
                            (SELECT count(*) FROM opportunity_match_evaluations
                             WHERE source_item_id = :source_item_id
                               AND source_item_version = :source_item_version
                               AND opportunity_id = :target_opportunity_id
                               AND opportunity_version = :target_opportunity_version
                               AND status = 'decisive_distinct') AS decisive_evaluations,
                            (SELECT count(*) FROM opportunity_match_decisions
                             WHERE least(opportunity_a_id, opportunity_b_id)
                                   = least(:source_opportunity_id, :target_opportunity_id)
                               AND greatest(opportunity_a_id, opportunity_b_id)
                                   = greatest(:source_opportunity_id, :target_opportunity_id)
                               AND outcome = 'distinct_opportunity') AS decisions,
                            (SELECT count(*) FROM cannot_link_constraints AS constraint_record
                             JOIN cannot_link_constraint_revisions AS constraint_revision
                               ON constraint_revision.constraint_id
                                 = constraint_record.constraint_id
                              AND constraint_revision.version = constraint_record.current_version
                              AND constraint_revision.status = constraint_record.current_status
                             WHERE constraint_revision.source_decision_id IN (
                                 SELECT decision_id FROM opportunity_match_decisions
                                 WHERE least(opportunity_a_id, opportunity_b_id)
                                       = least(:source_opportunity_id, :target_opportunity_id)
                                   AND greatest(opportunity_a_id, opportunity_b_id)
                                       = greatest(:source_opportunity_id, :target_opportunity_id)
                             )) AS constraints,
                            (SELECT count(*) FROM opportunity_match_resolution_cases
                             WHERE case_id = :case_id AND status = 'resolved') AS resolved_cases,
                            (SELECT count(*) FROM match_resolution_evidence_changes
                             WHERE source_item_id IN (:source_item_id, :target_item_id)
                               AND processed_at IS NOT NULL) AS processed_evidence_events
                        """
                    ),
                    {
                        "source_item_id": candidate.source_item_id,
                        "source_item_version": candidate.source_item_version,
                        "target_item_id": target_item.source_item_id,
                        "target_opportunity_id": candidate.opportunity_id,
                        "target_opportunity_version": candidate.opportunity_version.value,
                        "source_opportunity_id": source_opportunity.opportunity_id,
                        "case_id": opened.case.case_id,
                    },
                )
            ).one()
            revision_events = (
                await connection.execute(
                    text(
                        "SELECT event_type, status "
                        "FROM opportunity_match_resolution_case_revisions "
                        "WHERE case_id = :case_id ORDER BY revision"
                    ),
                    {"case_id": opened.case.case_id},
                )
            ).all()
        if tuple(verification) != (1, 2, 1, 1, 1, 1, 2):
            raise RuntimeError(
                f"The persisted matching workflow is incomplete: {tuple(verification)}"
            )
        if [(row.event_type, row.status) for row in revision_events] != [
            ("opened", "waiting_for_evidence"),
            ("evidence_changed", "ready_for_reevaluation"),
            ("evidence_changed", "ready_for_reevaluation"),
            ("resolved", "resolved"),
        ]:
            raise RuntimeError(
                "The resolution case does not contain the expected open/wake/resolve audit trail."
            )

        # A canonical snapshot with contradictory official identifiers must remain unresolved.
        conflict_at = datetime.now(UTC) - timedelta(seconds=5)
        conflict_source_item = _source_item(
            source_id,
            "synthetic-conflict-source",
            "SYNTHETIC-CONFLICT-SOURCE-2027",
            conflict_at,
        )
        conflict_target_item_a = _source_item(
            source_id,
            "synthetic-conflict-target-a",
            "SYNTHETIC-CONFLICT-TARGET-A-2027",
            conflict_at,
        )
        conflict_target_item_b = _source_item(
            source_id,
            "synthetic-conflict-target-b",
            "SYNTHETIC-CONFLICT-TARGET-B-2027",
            conflict_at,
        )
        conflict_source_opportunity = CanonicalOpportunity.create(
            title=_TITLE,
            category="RESEARCH_GRANT",
            source_item_ids=frozenset({conflict_source_item.source_item_id}),
            organizer="Synthetic Integration Agency",
            at=conflict_at,
        )
        conflict_target_opportunity = CanonicalOpportunity.create(
            title=_TITLE,
            category="RESEARCH_GRANT",
            source_item_ids=frozenset(
                {
                    conflict_target_item_a.source_item_id,
                    conflict_target_item_b.source_item_id,
                }
            ),
            organizer="Synthetic Integration Agency",
            at=conflict_at,
        )
        async with SqlAlchemyCatalogUnitOfWork(session_factory) as transaction:
            await transaction.source_items.add_initial(conflict_source_item)
            await transaction.source_items.add_initial(conflict_target_item_a)
            await transaction.source_items.add_initial(conflict_target_item_b)
            await transaction.opportunities.add_initial(conflict_source_opportunity)
            await transaction.opportunities.add_initial(conflict_target_opportunity)
            await transaction.commit()

        conflict_candidates = await GenerateOpportunityMatchCandidates(
            SqlAlchemyMatchingUnitOfWork(session_factory)
        ).execute(
            GenerateOpportunityMatchCandidatesCommand(
                source_item_id=conflict_source_item.source_item_id,
                source_item_version=conflict_source_item.version,
                source_opportunity=conflict_source_opportunity,
                retrieved_at=conflict_at,
                limit=100,
            )
        )
        conflict_candidate = next(
            (
                item
                for item in conflict_candidates.candidates
                if item.opportunity_id == conflict_target_opportunity.opportunity_id
            ),
            None,
        )
        if conflict_candidate is None:
            raise RuntimeError(
                "Candidate retrieval did not find the conflicting canonical snapshot."
            )

        async with SqlAlchemyCatalogUnitOfWork(session_factory) as transaction:
            current_conflict_source = await transaction.opportunities.get_current(
                conflict_source_opportunity.opportunity_id
            )
        if current_conflict_source is None:
            raise RuntimeError("The conflicting scenario source opportunity could not be reloaded.")

        conflict_initial_result = await evaluator.execute(
            EvaluateOpportunityMatchCandidateCommand(
                source_opportunity=current_conflict_source,
                candidate=conflict_candidate,
                evaluated_at=conflict_at,
            )
        )
        if (
            conflict_initial_result.status
            is not OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE
        ):
            raise RuntimeError("The conflicting scenario must initially lack identity evidence.")
        conflict_initial_record = await RecordOpportunityMatchEvaluation(
            SqlAlchemyMatchingUnitOfWork(session_factory)
        ).execute(
            RecordOpportunityMatchEvaluationCommand(
                evaluation=conflict_initial_result,
                evaluated_at=conflict_at,
            )
        )
        conflict_opened = await SynchronizeOpportunityMatchResolutionCase(
            SqlAlchemyMatchingUnitOfWork(session_factory)
        ).execute(
            SynchronizeOpportunityMatchResolutionCaseCommand(
                evaluation=conflict_initial_record.evaluation,
                occurred_at=conflict_at,
            )
        )
        if (
            conflict_opened.case is None
            or conflict_opened.case.status.value != "waiting_for_evidence"
        ):
            raise RuntimeError("The conflicting scenario did not open a waiting case.")

        conflict_evidence_at = conflict_at + timedelta(seconds=1)
        for item in (
            conflict_source_item,
            conflict_target_item_a,
            conflict_target_item_b,
        ):
            await _persist_assertions(
                session_factory,
                source_item=item,
                extractor=extractor,
                at=conflict_evidence_at,
            )
        conflict_evidence_changes = await ProcessMatchResolutionEvidenceChanges(
            SqlAlchemyMatchingUnitOfWork(session_factory)
        ).execute(
            ProcessMatchResolutionEvidenceChangesCommand(
                limit=10,
                processed_at=conflict_at + timedelta(seconds=2),
            )
        )
        if (
            conflict_evidence_changes.processed_event_count != 3
            or conflict_evidence_changes.woken_case_count != 3
        ):
            raise RuntimeError(
                "The conflicting assertions did not all wake their shared resolution case: "
                f"{conflict_evidence_changes}."
            )
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            conflict_ready_open_cases = (
                await transaction.match_resolution_cases.list_open_for_review(limit=10)
            )
            conflict_ready_open_count = (
                await transaction.match_resolution_cases.count_open_for_review()
            )
        if (
            len(conflict_ready_open_cases) != 1
            or conflict_ready_open_cases[0].case_id != conflict_opened.case.case_id
            or conflict_ready_open_cases[0].status.value != "ready_for_reevaluation"
            or conflict_ready_open_count != 1
        ):
            raise RuntimeError("The open queue did not expose the conflicting READY case.")
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            conflict_ready_detail = await transaction.match_resolution_cases.get_by_id(
                conflict_opened.case.case_id
            )
            conflict_ready_history = await transaction.match_resolution_cases.list_revisions(
                conflict_opened.case.case_id,
                limit=100,
            )
            conflict_ready_evaluations = await transaction.match_evaluations.get_many_by_ids(
                tuple(item.evaluation_id for item in conflict_ready_history)
            )
        if (
            conflict_ready_detail is None
            or conflict_ready_detail.status.value != "ready_for_reevaluation"
            or [item.event_type.value for item in conflict_ready_history]
            != ["opened", "evidence_changed", "evidence_changed", "evidence_changed"]
            or len(conflict_ready_evaluations) != len(conflict_ready_history)
            or any(
                evaluation.evaluation_id != revision.evaluation_id
                for revision, evaluation in zip(
                    conflict_ready_history,
                    conflict_ready_evaluations,
                    strict=True,
                )
            )
            or any(
                evaluation.status.value != "insufficient_evidence"
                for evaluation in conflict_ready_evaluations
            )
        ):
            raise RuntimeError(
                "The conflicting READY detail did not preserve its historical evaluations."
            )

        conflict_reevaluation = await ReevaluateReadyMatchResolutionCases(
            matching_unit_of_work_factory=lambda: SqlAlchemyMatchingUnitOfWork(session_factory),
            catalog_unit_of_work_factory=lambda: SqlAlchemyCatalogUnitOfWork(session_factory),
            evaluator_factory=build_evaluator,
        ).execute(ReevaluateReadyMatchResolutionCasesCommand(limit=10))
        if (
            conflict_reevaluation.ready_case_count != 1
            or conflict_reevaluation.processed_case_count != 1
            or conflict_reevaluation.resolved_case_count != 0
            or conflict_reevaluation.superseded_case_count != 0
            or conflict_reevaluation.waiting_case_count != 1
            or conflict_reevaluation.blocked_decision_count != 0
            or conflict_reevaluation.ambiguous_source_case_count != 0
        ):
            raise RuntimeError(
                "The READY worker did not preserve the conflicting case as unresolved: "
                f"{conflict_reevaluation}."
            )

        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            waiting_conflict_cases = (
                await transaction.match_resolution_cases.list_waiting_for_evidence(limit=10)
            )
            conflict_waiting_open_cases = (
                await transaction.match_resolution_cases.list_open_for_review(limit=10)
            )
            conflict_waiting_open_count = (
                await transaction.match_resolution_cases.count_open_for_review()
            )
        if (
            len(waiting_conflict_cases) != 1
            or waiting_conflict_cases[0].case_id != conflict_opened.case.case_id
            or waiting_conflict_cases[0].current_evaluation.status.value != "internal_conflict"
            or len(conflict_waiting_open_cases) != 1
            or conflict_waiting_open_cases[0].case_id != conflict_opened.case.case_id
            or conflict_waiting_open_cases[0].status.value != "waiting_for_evidence"
            or conflict_waiting_open_count != 1
        ):
            raise RuntimeError(
                "The contradictory canonical snapshot did not remain waiting for review."
            )
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            conflict_waiting_detail = await transaction.match_resolution_cases.get_by_id(
                conflict_opened.case.case_id
            )
            conflict_waiting_history = await transaction.match_resolution_cases.list_revisions(
                conflict_opened.case.case_id,
                limit=100,
            )
            conflict_history_count = await transaction.match_resolution_cases.count_revisions(
                conflict_opened.case.case_id
            )
            conflict_waiting_evaluations = await transaction.match_evaluations.get_many_by_ids(
                tuple(item.evaluation_id for item in conflict_waiting_history)
            )
        if (
            conflict_waiting_detail is None
            or conflict_waiting_detail.status.value != "waiting_for_evidence"
            or [item.event_type.value for item in conflict_waiting_history]
            != [
                "opened",
                "evidence_changed",
                "evidence_changed",
                "evidence_changed",
                "evidence_refreshed",
            ]
            or conflict_history_count != conflict_waiting_detail.revision
            or conflict_history_count != 5
            or len(conflict_waiting_evaluations) != len(conflict_waiting_history)
            or any(
                evaluation.evaluation_id != revision.evaluation_id
                for revision, evaluation in zip(
                    conflict_waiting_history,
                    conflict_waiting_evaluations,
                    strict=True,
                )
            )
            or conflict_waiting_evaluations[-1].status.value != "internal_conflict"
            or conflict_waiting_evaluations[-1] != conflict_waiting_detail.current_evaluation
        ):
            raise RuntimeError(
                "The conflicting case detail did not preserve its complete historical evaluations."
            )

        (
            conflict_current_trace_count,
            conflict_history_trace_count,
            conflict_current_field_assessment_count,
            conflict_history_field_assessment_count,
        ) = await _verify_case_assertion_trace(
            session_factory,
            case_id=conflict_opened.case.case_id,
            expected_source_versions={
                conflict_source_item.source_item_id: conflict_source_item.version,
                conflict_target_item_a.source_item_id: conflict_target_item_a.version,
                conflict_target_item_b.source_item_id: conflict_target_item_b.version,
            },
            at=datetime.now(UTC),
        )

        async with engine.connect() as connection:
            conflict_persistence = (
                await connection.execute(
                    text(
                        """
                        SELECT
                            (SELECT count(*) FROM opportunity_match_evaluations
                             WHERE source_item_id = :source_item_id
                               AND source_item_version = :source_item_version
                               AND opportunity_id = :target_opportunity_id
                               AND opportunity_version = :target_opportunity_version
                               AND status = 'internal_conflict') AS conflict_evaluations,
                            (SELECT count(*) FROM opportunity_match_decisions
                             WHERE least(opportunity_a_id, opportunity_b_id)
                                   = least(:source_opportunity_id, :target_opportunity_id)
                               AND greatest(opportunity_a_id, opportunity_b_id)
                                   = greatest(:source_opportunity_id, :target_opportunity_id))
                                AS pair_decisions,
                            (SELECT count(*) FROM cannot_link_constraints
                             WHERE opportunity_a_id = least(
                                 :source_opportunity_id, :target_opportunity_id
                             )
                               AND opportunity_b_id = greatest(
                                 :source_opportunity_id, :target_opportunity_id
                             )
                               AND current_status = 'active') AS active_constraints,
                            (SELECT count(*) FROM opportunity_match_resolution_cases
                             WHERE case_id = :case_id AND status = 'waiting_for_evidence')
                                AS waiting_cases,
                            (SELECT count(*) FROM match_resolution_evidence_changes
                             WHERE source_item_id IN (
                                 :source_item_id, :target_item_a_id, :target_item_b_id
                             ) AND processed_at IS NOT NULL) AS processed_events
                        """
                    ),
                    {
                        "source_item_id": conflict_candidate.source_item_id,
                        "source_item_version": conflict_candidate.source_item_version,
                        "target_opportunity_id": conflict_candidate.opportunity_id,
                        "target_opportunity_version": conflict_candidate.opportunity_version.value,
                        "source_opportunity_id": conflict_source_opportunity.opportunity_id,
                        "target_item_a_id": conflict_target_item_a.source_item_id,
                        "target_item_b_id": conflict_target_item_b.source_item_id,
                        "case_id": conflict_opened.case.case_id,
                    },
                )
            ).one()
            conflict_events = (
                await connection.execute(
                    text(
                        "SELECT event_type, status "
                        "FROM opportunity_match_resolution_case_revisions "
                        "WHERE case_id = :case_id ORDER BY revision"
                    ),
                    {"case_id": conflict_opened.case.case_id},
                )
            ).all()
        if tuple(conflict_persistence) != (1, 0, 0, 1, 3):
            raise RuntimeError(
                "The conflicting case persistence invariants failed: "
                f"{tuple(conflict_persistence)}."
            )
        if [(row.event_type, row.status) for row in conflict_events] != [
            ("opened", "waiting_for_evidence"),
            ("evidence_changed", "ready_for_reevaluation"),
            ("evidence_changed", "ready_for_reevaluation"),
            ("evidence_changed", "ready_for_reevaluation"),
            ("evidence_refreshed", "waiting_for_evidence"),
        ]:
            raise RuntimeError("The contradictory case audit trail is incomplete or out of order.")

        print(f"database={database_name}")
        print(f"retrieved_candidates={len(generated.candidates)}")
        print(f"initial_evaluation={initial_result.status.value}")
        print(f"case_after_initial_evaluation={opened.case.status.value}")
        print(f"open_queue_initial={initial_open_cases[0].status.value}")
        print(f"initial_case_history={len(initial_history)} event(s)")
        print(f"initial_historical_evaluations={len(initial_history_evaluations)}")
        print("evidence_assertions_persisted=2")
        print(f"evidence_events_processed={evidence_changes.processed_event_count}")
        print(f"cases_woken={evidence_changes.woken_case_count}")
        print(f"open_queue_after_evidence={ready_open_cases[0].status.value}")
        print(f"ready_cases_processed={reevaluation.processed_case_count}")
        print(f"open_queue_after_resolution={resolved_open_count}")
        print(f"resolved_case_history={len(resolved_history)} event(s)")
        print(f"resolved_historical_evaluations={len(resolved_history_evaluations)}")
        print(f"resolved_current_assertion_traces={resolved_current_trace_count}")
        print(f"resolved_history_assertion_traces={resolved_history_trace_count}")
        print(
            "resolved_current_field_assessments="
            f"{resolved_current_field_assessment_count}"
        )
        print(
            "resolved_history_field_assessments="
            f"{resolved_history_field_assessment_count}"
        )
        print(f"ready_cases_resolved={reevaluation.resolved_case_count}")
        print("decision=distinct_opportunity")
        print("cannot_link_constraint=persisted")
        print("case_final_status=resolved")
        print("case_audit_events=opened, evidence_changed, evidence_changed, resolved")
        print("distinct_case=resolved_with_cannot_link")
        print(f"conflict_events_processed={conflict_evidence_changes.processed_event_count}")
        print(f"conflict_open_queue_before_worker={conflict_ready_open_cases[0].status.value}")
        print(f"conflict_case_status={waiting_conflict_cases[0].status.value}")
        print(f"conflict_open_queue_after_worker={conflict_waiting_open_cases[0].status.value}")
        print(f"conflict_case_history={len(conflict_waiting_history)} event(s)")
        print(f"conflict_historical_evaluations={len(conflict_waiting_evaluations)}")
        print(f"conflict_current_assertion_traces={conflict_current_trace_count}")
        print(f"conflict_history_assertion_traces={conflict_history_trace_count}")
        print(
            "conflict_current_field_assessments="
            f"{conflict_current_field_assessment_count}"
        )
        print(
            "conflict_history_field_assessments="
            f"{conflict_history_field_assessment_count}"
        )
        print("conflict_evaluation=internal_conflict")
        print("conflict_decision=none")
        print("conflict_cannot_link=none")
        print("conflict_case_audit=opened, 3 evidence_changed, evidence_refreshed")
        print("verification=distinct lifecycle + unresolved conflicting-identifier lifecycle")
    finally:
        await engine.dispose()


def main() -> None:
    database_url = os.environ.get("EVENTLINK_DATABASE_URL")
    if not database_url:
        raise RuntimeError("EVENTLINK_DATABASE_URL must point to the temporary smoke database.")
    asyncio.run(_run(database_url))


if __name__ == "__main__":
    main()
