"""Tests for evidence-backed opportunity identity evaluation."""

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from opportunity_agent.application.contracts.commands.evaluate_opportunity_match_candidate import (
    EvaluateOpportunityMatchCandidateCommand,
)
from opportunity_agent.application.contracts.results.opportunity_match_evaluation_results import (
    OpportunityMatchEvaluationStatus,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    EvaluateOpportunityMatchCandidate,
)
from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    FieldAssertionAssessment,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)


class TestGrantsGovAssertionExtractor:
    analyzer_version = "grants-gov-structured-metadata-v1"
    prompt_version = "not_applicable_deterministic_extractor"
    schema_version = "grants-gov-assertions-v1"
    trusted_identity_field_paths = frozenset({"opportunity.identifier"})

    def extract(
        self,
        source_item: SourceItem,
        *,
        extracted_at: datetime | None = None,
    ) -> tuple[FieldAssertionAssessment, ...]:
        return ()


class TestRssAssertionExtractor:
    analyzer_version = "rss-labelled-metadata-v1"
    prompt_version = "not_applicable_deterministic_extractor"
    schema_version = "rss-opportunity-assertions-v1"
    trusted_identity_field_paths = frozenset()

    def extract(
        self,
        source_item: SourceItem,
        *,
        extracted_at: datetime | None = None,
    ) -> tuple[FieldAssertionAssessment, ...]:
        return ()


def make_opportunity(source_item_id, title):
    return CanonicalOpportunity.create(
        title=title,
        category="FELLOWSHIP",
        source_item_ids=frozenset({source_item_id}),
        at=NOW,
        organizer="Example Foundation",
    )


def make_candidate(source_item_id, target_opportunity_id):
    return MatchCandidate(
        source_item_id=source_item_id,
        source_item_version=2,
        opportunity_id=target_opportunity_id,
        opportunity_version=OpportunityVersion(1),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="canonical-title-trigram-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.91"),
    )


def make_assessment(field_path, value, assertion_id=None, status=AssertionStatus.EXPLICIT):
    if status is AssertionStatus.MISSING:
        return SimpleNamespace(field_path=field_path, status=status, assertions=())
    assertion = SimpleNamespace(
        field_path=field_path,
        value=value,
        status=status,
        assertion_id=assertion_id or new_entity_id(),
    )
    return SimpleNamespace(field_path=field_path, status=status, assertions=(assertion,))


class CatalogUow:
    def __init__(
        self,
        source_opportunity,
        target_opportunity,
        linked_versions,
        connector_ids=None,
    ):
        connector_ids = connector_ids or {}
        self.opportunities = SimpleNamespace(
            get_current=AsyncMock(return_value=source_opportunity),
            get_version=AsyncMock(return_value=target_opportunity),
            get_linked_source_item_version=AsyncMock(
                side_effect=lambda opportunity_id, source_item_id, *, opportunity_version=None: (
                    linked_versions.get(
                        (opportunity_id, source_item_id, opportunity_version),
                        linked_versions.get((opportunity_id, source_item_id, None)),
                    )
                )
            ),
        )
        self.source_items = SimpleNamespace(
            get_version=AsyncMock(
                side_effect=lambda source_item_id, version: SimpleNamespace(
                    source_item_id=source_item_id,
                    version=version,
                    provenance=SimpleNamespace(
                        connector_id=connector_ids.get(source_item_id, "grants-gov-api-v1")
                    ),
                )
            )
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None


class AssertionUow:
    def __init__(self, assessments_by_source):
        self.source_assertions = SimpleNamespace(
            list_assessments=AsyncMock(
                side_effect=lambda *, source_item_id, **kwargs: tuple(
                    assessments_by_source.get(source_item_id, ())
                )
            )
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None


def make_evaluator(
    source_identifier,
    target_identifier,
    *,
    include_titles=True,
    source_connector_id="grants-gov-api-v1",
    target_connector_id="grants-gov-api-v1",
):
    source_item_id = new_entity_id()
    target_item_id = new_entity_id()
    source_opportunity = make_opportunity(source_item_id, "Research Fellowship Alpha")
    target_opportunity = make_opportunity(target_item_id, "Research Fellowship Alpha")
    candidate = make_candidate(source_item_id, target_opportunity.opportunity_id)
    linked_versions = {
        (source_opportunity.opportunity_id, source_item_id, None): 2,
        (target_opportunity.opportunity_id, target_item_id, 1): 1,
    }
    source_assessments = []
    target_assessments = []
    if source_identifier is not None:
        source_assessments.append(make_assessment("opportunity.identifier", source_identifier))
    if target_identifier is not None:
        target_assessments.append(make_assessment("opportunity.identifier", target_identifier))
    if include_titles:
        source_assessments.append(make_assessment("opportunity.title", source_opportunity.title))
        target_assessments.append(make_assessment("opportunity.title", target_opportunity.title))
    catalog = CatalogUow(
        source_opportunity,
        target_opportunity,
        linked_versions,
        {
            source_item_id: source_connector_id,
            target_item_id: target_connector_id,
        },
    )
    assertions = AssertionUow(
        {
            source_item_id: tuple(source_assessments),
            target_item_id: tuple(target_assessments),
        }
    )
    return (
        EvaluateOpportunityMatchCandidate(
            catalog,
            assertions,
            {
                "grants-gov-api-v1": TestGrantsGovAssertionExtractor(),
                "rss-atom-feed-v1": TestRssAssertionExtractor(),
            },
        ),
        EvaluateOpportunityMatchCandidateCommand(source_opportunity, candidate, NOW),
        source_opportunity,
        target_opportunity,
        candidate,
        catalog,
        assertions,
    )


@pytest.mark.asyncio
async def test_equal_explicit_grants_identifiers_suggest_same_opportunity():
    evaluator, command, *_ = make_evaluator("GRANT-2026-01", "GRANT-2026-01")
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.DECISIVE_SAME
    assert result.suggested_outcome is MatchOutcome.SAME_OPPORTUNITY
    assert result.basis[0].criterion.value == "same_trusted_event_identifier"
    assert result.basis[0].assertion_ids


@pytest.mark.asyncio
async def test_different_explicit_grants_identifiers_suggest_distinct_opportunities():
    evaluator, command, *_ = make_evaluator("GRANT-2026-01", "GRANT-2026-02")
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT
    assert result.suggested_outcome is MatchOutcome.DISTINCT_OPPORTUNITY
    assert result.basis[0].criterion.value == "conflicting_trusted_event_identifiers"
    assert len(result.basis[0].assertion_ids) == 2


@pytest.mark.asyncio
async def test_conflicting_explicit_identifiers_within_one_snapshot_remain_unresolved():
    evaluator, command, source, target, candidate, _, assertions = make_evaluator(
        "GRANT-2026-01", "GRANT-2026-01"
    )
    source_identifier_a = make_assessment("opportunity.identifier", "GRANT-2026-01")
    source_identifier_b = make_assessment("opportunity.identifier", "GRANT-2026-02")
    target_identifier = make_assessment("opportunity.identifier", "GRANT-2026-01")
    source_title = make_assessment("opportunity.title", source.title)
    target_title = make_assessment("opportunity.title", target.title)
    source_item_id_under_test = candidate.source_item_id

    def load_assessments(*, source_item_id, **kwargs):
        if source_item_id == source_item_id_under_test:
            return (source_identifier_a, source_identifier_b, source_title)
        return (target_identifier, target_title)

    assertions.source_assertions.list_assessments.side_effect = load_assessments

    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT
    assert result.suggested_outcome is MatchOutcome.UNCERTAIN_MATCH
    assert result.basis[0].criterion.value == "unresolved_identity"
    assert set(result.basis[0].assertion_ids) == {
        source_identifier_a.assertions[0].assertion_id,
        source_identifier_b.assertions[0].assertion_id,
    }
    assert result.compared_source_item_count == 2


@pytest.mark.asyncio
async def test_field_level_conflicting_trusted_identifier_assessment_is_not_discarded():
    evaluator, command, source, target, candidate, _, assertions = make_evaluator(
        "GRANT-2026-01", "GRANT-2026-01"
    )
    first_claim = make_assessment("opportunity.identifier", "GRANT-2026-01").assertions[0]
    second_claim = make_assessment("opportunity.identifier", "GRANT-2026-02").assertions[0]
    conflicting_assessment = SimpleNamespace(
        field_path="opportunity.identifier",
        status=AssertionStatus.CONFLICTING,
        assertions=(first_claim, second_claim),
    )
    source_title = make_assessment("opportunity.title", source.title)
    target_identifier = make_assessment("opportunity.identifier", "GRANT-2026-01")
    target_title = make_assessment("opportunity.title", target.title)
    source_item_id_under_test = candidate.source_item_id

    def load_assessments(*, source_item_id, **kwargs):
        if source_item_id == source_item_id_under_test:
            return (conflicting_assessment, source_title)
        return (target_identifier, target_title)

    assertions.source_assertions.list_assessments.side_effect = load_assessments

    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT
    assert result.suggested_outcome is MatchOutcome.UNCERTAIN_MATCH
    assert set(result.basis[0].assertion_ids) == {
        first_claim.assertion_id,
        second_claim.assertion_id,
    }


@pytest.mark.asyncio
async def test_blank_explicit_trusted_identifier_is_ignored():
    evaluator, command, *_ = make_evaluator("", "", include_titles=False)
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE
    assert result.suggested_outcome is None
    assert result.basis == ()


@pytest.mark.asyncio
async def test_missing_identity_anchor_suggests_uncertain_and_uses_title_only_as_review_basis():
    evaluator, command, *_ = make_evaluator("GRANT-2026-01", None)
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.UNCERTAIN
    assert result.suggested_outcome is MatchOutcome.UNCERTAIN_MATCH
    assert result.basis[0].criterion.value == "unresolved_identity"
    assert len(result.basis[0].assertion_ids) == 3
    assert "Title similarity" in result.rationale


@pytest.mark.asyncio
async def test_no_explicit_identity_or_title_evidence_returns_insufficient_without_basis():
    evaluator, command, *_ = make_evaluator(None, None, include_titles=False)
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE
    assert result.suggested_outcome is None
    assert result.basis == ()


@pytest.mark.asyncio
async def test_rss_titles_are_read_as_review_evidence_without_becoming_identity_proof():
    evaluator, command, *_ = make_evaluator(
        None,
        None,
        source_connector_id="rss-atom-feed-v1",
        target_connector_id="rss-atom-feed-v1",
    )
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.UNCERTAIN
    assert result.suggested_outcome is MatchOutcome.UNCERTAIN_MATCH
    assert result.basis[0].criterion.value == "unresolved_identity"
    assert len(result.basis[0].assertion_ids) == 2
    assert result.compared_source_item_count == 2


@pytest.mark.asyncio
async def test_explicit_identifier_from_rss_is_not_a_trusted_identity_anchor():
    evaluator, command, *_ = make_evaluator(
        "UNVERIFIED-FEED-ID",
        "UNVERIFIED-FEED-ID",
        source_connector_id="rss-atom-feed-v1",
        target_connector_id="rss-atom-feed-v1",
    )
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.UNCERTAIN
    assert result.suggested_outcome is MatchOutcome.UNCERTAIN_MATCH
    assert len(result.basis[0].assertion_ids) == 2


@pytest.mark.asyncio
async def test_grants_identifier_and_rss_title_remain_uncertain_across_sources():
    evaluator, command, *_ = make_evaluator(
        "GRANT-2026-01",
        None,
        source_connector_id="grants-gov-api-v1",
        target_connector_id="rss-atom-feed-v1",
    )
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.UNCERTAIN
    assert result.suggested_outcome is MatchOutcome.UNCERTAIN_MATCH
    assert result.basis[0].criterion.value == "unresolved_identity"
    assert len(result.basis[0].assertion_ids) == 3
    assert result.compared_source_item_count == 2


@pytest.mark.asyncio
async def test_inferred_identifiers_are_not_used_as_identity_proof():
    evaluator, command, source, target, candidate, catalog, assertions = make_evaluator(
        "GRANT-2026-01", "GRANT-2026-01", include_titles=False
    )
    source_assessment = make_assessment(
        "opportunity.identifier", "GRANT-2026-01", status=AssertionStatus.INFERRED
    )
    target_assessment = make_assessment(
        "opportunity.identifier", "GRANT-2026-01", status=AssertionStatus.INFERRED
    )

    def inferred_assessments(*, source_item_id, **kwargs):
        return (
            (source_assessment,)
            if source_item_id == candidate.source_item_id
            else (target_assessment,)
        )

    assertions.source_assertions.list_assessments.side_effect = inferred_assessments
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE
    assert result.suggested_outcome is None


@pytest.mark.asyncio
async def test_source_version_mismatch_marks_candidate_stale():
    evaluator, command, source, target, candidate, catalog, _ = make_evaluator(
        "GRANT-2026-01", "GRANT-2026-01"
    )
    catalog.opportunities.get_linked_source_item_version.side_effect = lambda *args, **kwargs: 99
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.STALE_CANDIDATE
    assert result.suggested_outcome is None


@pytest.mark.asyncio
async def test_candidate_with_noncurrent_target_canonical_version_is_stale():
    evaluator, command, source, target, candidate, catalog, _ = make_evaluator(
        "GRANT-2026-01", "GRANT-2026-01"
    )
    catalog.opportunities.get_current.side_effect = lambda opportunity_id: (
        source
        if opportunity_id == source.opportunity_id
        else SimpleNamespace(version=OpportunityVersion(2))
    )
    result = await evaluator.execute(command)

    assert result.status is OpportunityMatchEvaluationStatus.STALE_CANDIDATE
    assert result.suggested_outcome is None
