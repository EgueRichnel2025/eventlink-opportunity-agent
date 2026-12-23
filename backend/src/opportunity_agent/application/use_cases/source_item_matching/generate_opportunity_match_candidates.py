"""Retrieve and persist candidate pairs without making opportunity identity decisions."""

from datetime import UTC, datetime
from decimal import Decimal

from opportunity_agent.application.contracts.commands.generate_opportunity_match_candidates import (
    GenerateOpportunityMatchCandidatesCommand,
)
from opportunity_agent.application.contracts.results.opportunity_match_candidate_results import (
    GenerateOpportunityMatchCandidatesResult,
)
from opportunity_agent.application.ports.transactions.matching_unit_of_work import (
    MatchingUnitOfWork,
)
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation

_RETRIEVAL_VERSION = "canonical-title-trigram-v1"
_SIMILARITY_THRESHOLD = Decimal("0.35")
_MAX_LIMIT = 100


class GenerateOpportunityMatchCandidates:
    """Create append-only retrieval observations for a projected source publication."""

    def __init__(self, unit_of_work: MatchingUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: GenerateOpportunityMatchCandidatesCommand,
    ) -> GenerateOpportunityMatchCandidatesResult:
        if type(command.source_item_version) is not int or command.source_item_version < 1:
            raise InvalidValueObject("Candidate source item version must be a positive integer.")
        if command.source_item_id not in command.source_opportunity.source_item_ids:
            raise InvariantViolation(
                "MATCH_CANDIDATE_SOURCE_NOT_LINKED",
                "The projected opportunity must contain the source item being compared.",
            )
        if type(command.limit) is not int or not 1 <= command.limit <= _MAX_LIMIT:
            raise InvalidValueObject("Candidate retrieval limit must be between 1 and 100.")

        retrieved_at = command.retrieved_at or datetime.now(UTC)
        if retrieved_at.tzinfo is None or retrieved_at.utcoffset() is None:
            raise InvalidValueObject("Candidate retrieval timestamp must be timezone-aware.")

        source = command.source_opportunity
        async with self._unit_of_work as transaction:
            discovered = await transaction.match_candidates.retrieve_for_opportunity(
                source_item_id=command.source_item_id,
                source_item_version=command.source_item_version,
                source_opportunity_id=source.opportunity_id,
                title=source.title,
                category=source.category,
                organizer=source.organizer,
                retrieved_at=retrieved_at,
                retrieval_version=_RETRIEVAL_VERSION,
                similarity_threshold=_SIMILARITY_THRESHOLD,
                limit=command.limit,
            )
            existing = await transaction.match_candidates.list_for_source_item(
                command.source_item_id,
                command.source_item_version,
            )
            known_keys = {
                (candidate.identity_key, candidate.retrieval_version) for candidate in existing
            }
            created: list[MatchCandidate] = []
            for candidate in discovered:
                if (
                    candidate.source_item_id != command.source_item_id
                    or candidate.source_item_version != command.source_item_version
                    or candidate.opportunity_id == source.opportunity_id
                ):
                    raise InvariantViolation(
                        "INVALID_MATCH_CANDIDATE_RETRIEVAL_RESULT",
                        "Candidate retrieval returned a pair outside the requested source scope.",
                    )
                key = (candidate.identity_key, candidate.retrieval_version)
                if key in known_keys:
                    continue
                await transaction.match_candidates.add(candidate)
                known_keys.add(key)
                created.append(candidate)

            if created:
                await transaction.commit()

        return GenerateOpportunityMatchCandidatesResult(
            candidates=tuple(discovered),
            created_count=len(created),
            already_recorded_count=len(discovered) - len(created),
        )
