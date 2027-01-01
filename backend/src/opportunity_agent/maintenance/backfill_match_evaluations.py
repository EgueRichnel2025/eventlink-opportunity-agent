"""Backfill evidence evaluations for existing match candidates in bounded, resumable pages.

The command never fetches source data and never records match decisions. It is a dry run
unless ``--apply`` is supplied. Applied evaluations are fingerprint-deduplicated and
unresolved cases are synchronized through the same application use cases as ingestion.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from opportunity_agent.application.contracts.commands.evaluate_opportunity_match_candidate import (
    EvaluateOpportunityMatchCandidateCommand,
)
from opportunity_agent.application.contracts.commands.record_opportunity_match_evaluation import (
    RecordOpportunityMatchEvaluationCommand,
)
from opportunity_agent.application.contracts.commands.sync_match_resolution_case import (
    SynchronizeOpportunityMatchResolutionCaseCommand,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    EvaluateOpportunityMatchCandidate,
    RecordOpportunityMatchEvaluation,
    SynchronizeOpportunityMatchResolutionCase,
)
from opportunity_agent.configuration.sections.worker import WorkerRuntimeSettings
from opportunity_agent.domain.matching.value_objects.opportunity_match_evaluation_status import (
    OpportunityMatchEvaluationStatus,
)
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.edx_course_catalog_metadata_extractor import (
    EdXCourseCatalogMetadataExtractor,
)
from opportunity_agent.integrations.eu_funding_tenders_metadata_extractor import (
    EUFundingTendersMetadataExtractor,
)
from opportunity_agent.integrations.grants_gov_metadata_extractor import (
    GrantsGovMetadataExtractor,
)
from opportunity_agent.integrations.jubajobs_metadata_extractor import (
    JubaJobsMetadataExtractor,
)
from opportunity_agent.integrations.rss_opportunity_metadata_extractor import (
    RssOpportunityMetadataExtractor,
)
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.transactions import (
    SqlAlchemyCatalogUnitOfWork,
    SqlAlchemyMatchingUnitOfWork,
    SqlAlchemySourceAssertionUnitOfWork,
)

_UNRESOLVED_STATUSES = {
    OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
    OpportunityMatchEvaluationStatus.UNCERTAIN,
    OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE,
}
_UNRESOLVED_STATUS_VALUES = {status.value for status in _UNRESOLVED_STATUSES}


def _bounded_int(minimum: int, maximum: int):
    def parse(value: str) -> int:
        try:
            parsed = int(value)
        except ValueError as error:
            raise argparse.ArgumentTypeError("Expected an integer.") from error
        if not minimum <= parsed <= maximum:
            raise argparse.ArgumentTypeError(f"Value must be between {minimum} and {maximum}.")
        return parsed

    return parse


def build_parser() -> argparse.ArgumentParser:
    """Build CLI arguments; writes are opt-in and each invocation is strictly bounded."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Persist evaluations and unresolved review cases (never match decisions).",
    )
    parser.add_argument(
        "--limit",
        type=_bounded_int(1, 5_000),
        default=100,
        help="Maximum candidates to inspect in this invocation (default: 100; max: 5000).",
    )
    parser.add_argument(
        "--batch-size",
        type=_bounded_int(1, 100),
        default=25,
        help="Candidates per keyset page (default: 25; max: 100).",
    )
    parser.add_argument(
        "--after-candidate-id",
        type=UUID,
        default=None,
        help="Resume after the previous UUID in the selected scan order.",
    )
    parser.add_argument(
        "--oldest-first",
        action="store_true",
        help="Scan oldest candidate UUIDs first; the default prioritizes newest records.",
    )
    return parser


async def run_backfill(
    *,
    session_factory,
    limit: int,
    batch_size: int,
    after_candidate_id: UUID | None,
    apply: bool,
    newest_first: bool = True,
) -> dict[str, object]:
    """Evaluate a bounded cursor range; only ``apply=True`` performs database writes."""
    cursor: EntityId | None = EntityId(after_candidate_id) if after_candidate_id else None
    scanned = 0
    skipped_without_source_opportunity = 0
    skipped_ambiguous_source_opportunity = 0
    recorded = 0
    reused = 0
    synchronized_cases = 0
    statuses: Counter[str] = Counter()
    evaluator = EvaluateOpportunityMatchCandidate(
        catalog_unit_of_work=SqlAlchemyCatalogUnitOfWork(session_factory),
        source_assertion_unit_of_work=SqlAlchemySourceAssertionUnitOfWork(session_factory),
        assertion_extractors={
            "edx-course-catalog-api-v1": EdXCourseCatalogMetadataExtractor(),
            "grants-gov-api-v1": GrantsGovMetadataExtractor(),
            "eu-funding-tenders-api-v1": EUFundingTendersMetadataExtractor(),
            "rss-atom-feed-v1": RssOpportunityMetadataExtractor(),
            "jubajobs-jobs-rss-v1": JubaJobsMetadataExtractor(),
            "jubajobs-tenders-rss-v1": JubaJobsMetadataExtractor(),
            "jubajobs-opportunities-rss-v1": JubaJobsMetadataExtractor(),
        },
    )
    record_evaluation = RecordOpportunityMatchEvaluation(
        SqlAlchemyMatchingUnitOfWork(session_factory)
    )
    synchronize_case = SynchronizeOpportunityMatchResolutionCase(
        SqlAlchemyMatchingUnitOfWork(session_factory)
    )

    while scanned < limit:
        page_size = min(batch_size, limit - scanned)
        async with SqlAlchemyMatchingUnitOfWork(session_factory) as transaction:
            page = await transaction.match_candidates.list_page_after(
                cursor,
                limit=page_size,
                newest_first=newest_first,
            )
        if not page:
            break

        source_opportunities: dict[EntityId, tuple[CanonicalOpportunity, ...]] = {}
        async with SqlAlchemyCatalogUnitOfWork(session_factory) as transaction:
            for _, candidate in page:
                if candidate.source_item_id not in source_opportunities:
                    source_opportunities[
                        candidate.source_item_id
                    ] = await transaction.opportunities.list_current_for_source_item(
                        candidate.source_item_id
                    )

        for candidate_id, candidate in page:
            cursor = candidate_id
            scanned += 1
            linked = source_opportunities[candidate.source_item_id]
            if not linked:
                skipped_without_source_opportunity += 1
                continue
            if len(linked) != 1:
                skipped_ambiguous_source_opportunity += 1
                continue

            evaluated_at = datetime.now(UTC)
            result = await evaluator.execute(
                EvaluateOpportunityMatchCandidateCommand(
                    source_opportunity=linked[0],
                    candidate=candidate,
                    evaluated_at=evaluated_at,
                )
            )
            statuses[result.status.value] += 1
            if not apply:
                continue

            persisted = await record_evaluation.execute(
                RecordOpportunityMatchEvaluationCommand(
                    evaluation=result,
                    evaluated_at=evaluated_at,
                )
            )
            if persisted.already_recorded:
                reused += 1
            else:
                recorded += 1
            synchronized = await synchronize_case.execute(
                SynchronizeOpportunityMatchResolutionCaseCommand(
                    evaluation=persisted.evaluation,
                    occurred_at=evaluated_at,
                    closure_rationale=result.rationale,
                )
            )
            if result.status in _UNRESOLVED_STATUSES and synchronized.case is not None:
                synchronized_cases += 1

    return {
        "mode": "apply" if apply else "dry-run",
        "candidate_limit": limit,
        "batch_size": batch_size,
        "scan_order": "newest_first" if newest_first else "oldest_first",
        "scanned": scanned,
        "evaluated": sum(statuses.values()),
        "skipped_without_source_opportunity": skipped_without_source_opportunity,
        "skipped_ambiguous_source_opportunity": skipped_ambiguous_source_opportunity,
        "status_counts": dict(sorted(statuses.items())),
        "would_open_or_refresh_review_cases": sum(
            count for status, count in statuses.items() if status in _UNRESOLVED_STATUS_VALUES
        ),
        "evaluations_inserted": recorded,
        "evaluations_reused": reused,
        "unresolved_cases_synchronized": synchronized_cases,
        "last_candidate_id": str(cursor) if cursor is not None else None,
        "match_decisions_written": 0,
        "external_source_requests": 0,
    }


async def _run_from_environment(args: argparse.Namespace) -> dict[str, object]:
    settings = WorkerRuntimeSettings()
    engine = create_postgres_async_engine(
        settings.require_database_url(),
        pool_settings=settings.create_pool_settings(),
    )
    try:
        return await run_backfill(
            session_factory=create_async_session_factory(engine),
            limit=args.limit,
            batch_size=args.batch_size,
            after_candidate_id=args.after_candidate_id,
            apply=args.apply,
            newest_first=not args.oldest_first,
        )
    finally:
        await engine.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    """Run the dry-run or explicitly requested bounded write pass."""
    args = build_parser().parse_args(argv)
    summary = asyncio.run(_run_from_environment(args))
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
