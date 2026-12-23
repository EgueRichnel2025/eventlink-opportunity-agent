"""Tests for retrieval-only candidate generation and idempotent persistence."""

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from opportunity_agent.application.contracts.commands.generate_opportunity_match_candidates import (
    GenerateOpportunityMatchCandidatesCommand,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    GenerateOpportunityMatchCandidates,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)


def make_opportunity(source_item_id):
    return CanonicalOpportunity.create(
        title="Research Fellowship for West African Students",
        category="FELLOWSHIP",
        source_item_ids=frozenset({source_item_id}),
        at=NOW,
        organizer="Example Foundation",
    )


def make_candidate(source_item_id, opportunity_id):
    return MatchCandidate(
        source_item_id=source_item_id,
        source_item_version=2,
        opportunity_id=opportunity_id,
        opportunity_version=OpportunityVersion(4),
        retrieval_methods=frozenset(
            {
                CandidateRetrievalMethod.TRIGRAM_SIMILARITY,
                CandidateRetrievalMethod.STRUCTURED_FILTER,
            }
        ),
        retrieval_version="canonical-title-trigram-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.83"),
    )


class CandidateRepository:
    def __init__(self, discovered, existing=()):
        self.discovered = tuple(discovered)
        self.existing = tuple(existing)
        self.added = []
        self.retrieve_for_opportunity = AsyncMock(return_value=self.discovered)
        self.list_for_source_item = AsyncMock(return_value=self.existing)

    async def add(self, candidate):
        self.added.append(candidate)


class UnitOfWork:
    def __init__(self, repository):
        self.match_candidates = repository
        self.commit = AsyncMock()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None


@pytest.mark.asyncio
async def test_generation_persists_version_scoped_candidates_without_deciding_identity():
    source_item_id = new_entity_id()
    source_opportunity = make_opportunity(source_item_id)
    candidate = make_candidate(source_item_id, new_entity_id())
    repository = CandidateRepository([candidate])
    unit_of_work = UnitOfWork(repository)

    result = await GenerateOpportunityMatchCandidates(unit_of_work).execute(
        GenerateOpportunityMatchCandidatesCommand(
            source_item_id=source_item_id,
            source_item_version=2,
            source_opportunity=source_opportunity,
            retrieved_at=NOW,
        )
    )

    assert result.candidates == (candidate,)
    assert result.created_count == 1
    assert result.already_recorded_count == 0
    assert repository.added == [candidate]
    unit_of_work.commit.assert_awaited_once()
    repository.retrieve_for_opportunity.assert_awaited_once()
    assert repository.retrieve_for_opportunity.await_args.kwargs["similarity_threshold"] == Decimal(
        "0.35"
    )


@pytest.mark.asyncio
async def test_generation_is_idempotent_for_same_pair_versions_and_retrieval_version():
    source_item_id = new_entity_id()
    candidate = make_candidate(source_item_id, new_entity_id())
    repository = CandidateRepository([candidate], existing=[candidate])
    unit_of_work = UnitOfWork(repository)

    result = await GenerateOpportunityMatchCandidates(unit_of_work).execute(
        GenerateOpportunityMatchCandidatesCommand(
            source_item_id=source_item_id,
            source_item_version=2,
            source_opportunity=make_opportunity(source_item_id),
            retrieved_at=NOW,
        )
    )

    assert result.created_count == 0
    assert result.already_recorded_count == 1
    assert repository.added == []
    unit_of_work.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_generation_rejects_candidate_from_another_source_scope():
    source_item_id = new_entity_id()
    candidate = make_candidate(new_entity_id(), new_entity_id())
    unit_of_work = UnitOfWork(CandidateRepository([candidate]))

    with pytest.raises(InvariantViolation, match="outside the requested source scope"):
        await GenerateOpportunityMatchCandidates(unit_of_work).execute(
            GenerateOpportunityMatchCandidatesCommand(
                source_item_id=source_item_id,
                source_item_version=2,
                source_opportunity=make_opportunity(source_item_id),
                retrieved_at=NOW,
            )
        )

    unit_of_work.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_generation_rejects_source_not_linked_to_projected_opportunity():
    source_item_id = new_entity_id()
    other_source_id = new_entity_id()
    unit_of_work = UnitOfWork(CandidateRepository([]))

    with pytest.raises(InvariantViolation, match="must contain the source item"):
        await GenerateOpportunityMatchCandidates(unit_of_work).execute(
            GenerateOpportunityMatchCandidatesCommand(
                source_item_id=source_item_id,
                source_item_version=1,
                source_opportunity=make_opportunity(other_source_id),
                retrieved_at=NOW,
            )
        )

    unit_of_work.commit.assert_not_awaited()
