"""Tests for pre-canonical Source Item identity decisions."""

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from opportunity_agent.application.contracts.commands.evaluate_source_item_deduplication import (
    EvaluateSourceItemDeduplicationCommand,
)
from opportunity_agent.application.use_cases.source_item_deduplication import (
    EvaluateSourceItemDeduplication,
)
from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.source_item_deduplication_outcome import (
    SourceItemDeduplicationOutcome,
)
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.domain.validation.entities.opportunity_validation_assessment import (
    OpportunityFieldEvidenceAssessment,
)
from opportunity_agent.domain.validation.entities.source_item_validation_assessment import (
    SourceItemValidationAssessment,
)
from opportunity_agent.domain.validation.value_objects.source_item_validation_status import (
    SourceItemValidationStatus,
)

NOW = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)
CONNECTOR_ID = "grants-gov-api-v1"


class TestGrantsGovExtractor:
    analyzer_version = "grants-gov-structured-metadata-v1"
    prompt_version = "not_applicable_deterministic_extractor"
    schema_version = "grants-gov-assertions-v1"
    trusted_identity_field_paths = frozenset({"opportunity.identifier"})


def make_item(title="Research fellowship"):
    source_id = new_entity_id()
    return SourceItem.create(
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id=f"external-{new_entity_id()}",
            canonical_url=f"https://organizer.example/opportunities/{new_entity_id()}",
        ),
        provenance=SourceProvenance(
            source_id=source_id,
            connector_id=CONNECTOR_ID,
            original_url="https://organizer.example/opportunities/current",
            retrieved_at=NOW,
        ),
        content_fingerprint="a" * 64,
        title=title,
    )


def make_validation(item, *, accepted=True):
    if accepted:
        fields = (
            OpportunityFieldEvidenceAssessment(
                field_path="opportunity.identifier",
                status=AssertionStatus.EXPLICIT,
                required=True,
                critical=True,
                source_item_ids=(item.source_item_id,),
                assertion_ids=(new_entity_id(),),
                evidence_ids=(new_entity_id(),),
                has_authoritative_explicit_evidence=True,
            ),
        )
        return SourceItemValidationAssessment.create(
            source_item_id=item.source_item_id,
            source_id=item.identity.source_id,
            source_item_version=item.version,
            candidate_category="scholarship",
            context_key="general",
            status=SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION,
            policy_version="source-item-validation-v1",
            analyzer_version=TestGrantsGovExtractor.analyzer_version,
            prompt_version=TestGrantsGovExtractor.prompt_version,
            schema_version=TestGrantsGovExtractor.schema_version,
            source_authorization_version=2,
            validation_profile_id=new_entity_id(),
            validation_profile_revision=1,
            validation_profile_version="scholarship-v1",
            evaluated_at=NOW,
            evaluation_key="a" * 64,
            fields=fields,
            reasons=(),
        )
    return SourceItemValidationAssessment.create(
        source_item_id=item.source_item_id,
        source_id=item.identity.source_id,
        source_item_version=item.version,
        candidate_category="scholarship",
        context_key="general",
        status=SourceItemValidationStatus.NO_APPROVED_PROFILE,
        policy_version="source-item-validation-v1",
        analyzer_version=TestGrantsGovExtractor.analyzer_version,
        prompt_version=TestGrantsGovExtractor.prompt_version,
        schema_version=TestGrantsGovExtractor.schema_version,
        source_authorization_version=None,
        validation_profile_id=None,
        validation_profile_revision=None,
        validation_profile_version=None,
        evaluated_at=NOW,
        evaluation_key="b" * 64,
        fields=(),
        reasons=("no_approved_profile",),
    )


def field_assertion(field_path, value):
    assertion = SimpleNamespace(
        field_path=field_path,
        value=value,
        status=AssertionStatus.EXPLICIT,
        assertion_id=new_entity_id(),
    )
    return SimpleNamespace(
        field_path=field_path,
        status=AssertionStatus.EXPLICIT,
        assertions=(assertion,),
    )


def make_target(item, title="Research fellowship"):
    return CanonicalOpportunity.create(
        title=title,
        category="scholarship",
        source_item_ids=frozenset({item.source_item_id}),
        at=NOW,
        organizer="Example Foundation",
    )


def make_candidate(
    item, target, *, at=NOW, method=CandidateRetrievalMethod.EXACT_EXTERNAL_IDENTIFIER
):
    return MatchCandidate(
        source_item_id=item.source_item_id,
        source_item_version=item.version,
        opportunity_id=target.opportunity_id,
        opportunity_version=target.version,
        retrieval_methods=frozenset({method}),
        retrieval_version="source-item-precanonical-retrieval-v1",
        retrieved_at=at,
        retrieval_score=Decimal("0.94")
        if method is CandidateRetrievalMethod.TRIGRAM_SIMILARITY
        else None,
    )


class MemoryUnitOfWork:
    def __init__(
        self,
        *,
        item,
        validation,
        assertions_by_item,
        candidates=(),
        targets=(),
        target_items=(),
        existing=(),
    ):
        self.items = {item.source_item_id: item}
        self.items.update({target_item.source_item_id: target_item for target_item in target_items})
        self.targets = {target.opportunity_id: target for target in targets}
        self.source_items = SimpleNamespace(
            get_current=AsyncMock(return_value=item),
            get_version=AsyncMock(
                side_effect=lambda sid, version: (
                    self.items[sid]
                    if sid in self.items
                    and self.items[sid] is not None
                    and self.items[sid].version == version
                    else None
                )
            ),
        )
        self.source_item_validation_assessments = SimpleNamespace(
            get_by_evaluation_key=AsyncMock(
                side_effect=lambda key: validation if key == validation.evaluation_key else None
            )
        )
        self.source_assertions = SimpleNamespace(
            list_assessments=AsyncMock(
                side_effect=lambda *, source_item_id, **kwargs: tuple(
                    assertions_by_item.get(source_item_id, ())
                )
            )
        )
        self.opportunities = SimpleNamespace(
            get_current=AsyncMock(side_effect=lambda oid, for_update=False: self.targets.get(oid)),
            get_linked_source_item_version=AsyncMock(return_value=1),
        )
        self.match_candidates = SimpleNamespace(
            retrieve_for_source_item=AsyncMock(return_value=tuple(candidates)),
            list_for_source_item=AsyncMock(return_value=tuple(existing)),
            add=AsyncMock(),
        )
        self.source_item_deduplication_decisions = SimpleNamespace(
            add_or_get=AsyncMock(side_effect=lambda decision: (decision, True))
        )
        self.commit = AsyncMock()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None


def build(
    item,
    validation,
    *,
    source_identifier="DOE-FELLOWSHIP-2027",
    target_items=(),
    target_identifiers=(),
    candidates=(),
    existing=(),
    targets=(),
):
    assertions = {
        item.source_item_id: (
            (field_assertion("opportunity.identifier", source_identifier),)
            if source_identifier is not None
            else ()
        )
    }
    canonical_targets = list(targets)
    if not canonical_targets:
        canonical_targets = [make_target(target_item) for target_item in target_items]
    for target_item, identifier in zip(target_items, target_identifiers, strict=True):
        assertions[target_item.source_item_id] = (
            (field_assertion("opportunity.identifier", identifier),)
            if identifier is not None
            else ()
        )
    uow = MemoryUnitOfWork(
        item=item,
        validation=validation,
        assertions_by_item=assertions,
        candidates=candidates,
        targets=canonical_targets,
        target_items=target_items,
        existing=existing,
    )
    use_case = EvaluateSourceItemDeduplication(
        uow,
        assertion_extractors={CONNECTOR_ID: TestGrantsGovExtractor()},
        clock=lambda: NOW,
    )
    command = EvaluateSourceItemDeduplicationCommand(
        source_item_id=item.source_item_id,
        source_item_version=item.version,
        validation_evaluation_key=validation.evaluation_key,
        evaluated_at=NOW,
    )
    return use_case, command, uow, canonical_targets


@pytest.mark.asyncio
async def test_nonaccepted_stage_a_result_is_review_required_without_candidate_retrieval():
    item = make_item()
    use_case, command, uow, _ = build(item, make_validation(item, accepted=False))
    result = await use_case.execute(command)
    assert result.decision.outcome is SourceItemDeduplicationOutcome.REVIEW_REQUIRED
    assert result.decision.reasons == ("no_approved_validation_profile",)
    uow.match_candidates.retrieve_for_source_item.assert_not_awaited()
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_accepted_item_without_candidates_returns_create_new():
    item = make_item()
    use_case, command, uow, _ = build(item, make_validation(item))
    result = await use_case.execute(command)
    assert result.decision.outcome is SourceItemDeduplicationOutcome.CREATE_NEW
    assert result.decision.selected_opportunity_id is None
    assert result.decision.reasons == ("no_existing_canonical_candidate_found",)
    uow.match_candidates.retrieve_for_source_item.assert_awaited_once()
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_same_explicit_trusted_identifier_links_to_one_unique_candidate():
    item, target_item = make_item(), make_item()
    target = make_target(target_item)
    candidate = make_candidate(item, target)
    use_case, command, uow, _ = build(
        item,
        make_validation(item),
        target_items=(target_item,),
        target_identifiers=("DOE-FELLOWSHIP-2027",),
        candidates=(candidate,),
        targets=(target,),
    )
    result = await use_case.execute(command)
    assert result.decision.outcome is SourceItemDeduplicationOutcome.LINK_TO_EXISTING
    assert result.decision.selected_opportunity_id == target.opportunity_id
    assert result.decision.selected_opportunity_version == OpportunityVersion(1)
    assert result.decision.candidates[0].outcome is MatchOutcome.SAME_OPPORTUNITY
    uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_similar_title_with_different_trusted_identifier_creates_new_opportunity():
    title = "Research fellowship for West African students"
    item, target_item = make_item(title), make_item(title)
    target = make_target(target_item, title)
    candidate = make_candidate(item, target, method=CandidateRetrievalMethod.TRIGRAM_SIMILARITY)
    use_case, command, _, _ = build(
        item,
        make_validation(item),
        target_items=(target_item,),
        target_identifiers=("DIFFERENT-OFFICIAL-ID-2027",),
        candidates=(candidate,),
        targets=(target,),
    )
    result = await use_case.execute(command)
    assert result.decision.outcome is SourceItemDeduplicationOutcome.CREATE_NEW
    assert result.decision.candidates[0].outcome is MatchOutcome.DISTINCT_OPPORTUNITY
    assert result.decision.selected_opportunity_id is None


@pytest.mark.asyncio
async def test_similar_title_without_target_identity_is_ambiguous_not_linked():
    item, target_item = make_item(), make_item()
    target = make_target(target_item)
    candidate = make_candidate(item, target, method=CandidateRetrievalMethod.TRIGRAM_SIMILARITY)
    use_case, command, _, _ = build(
        item,
        make_validation(item),
        target_items=(target_item,),
        target_identifiers=(None,),
        candidates=(candidate,),
        targets=(target,),
    )
    result = await use_case.execute(command)
    assert result.decision.outcome is SourceItemDeduplicationOutcome.AMBIGUOUS
    assert result.decision.selected_opportunity_id is None
    assert result.decision.candidates[0].outcome is MatchOutcome.UNCERTAIN_MATCH


@pytest.mark.asyncio
async def test_multiple_canonical_targets_with_same_identifier_are_ambiguous():
    item, target_a, target_b = make_item(), make_item(), make_item()
    canonical_a, canonical_b = make_target(target_a), make_target(target_b)
    candidates = (make_candidate(item, canonical_a), make_candidate(item, canonical_b))
    use_case, command, _, _ = build(
        item,
        make_validation(item),
        target_items=(target_a, target_b),
        target_identifiers=("DOE-FELLOWSHIP-2027", "DOE-FELLOWSHIP-2027"),
        candidates=candidates,
        targets=(canonical_a, canonical_b),
    )
    result = await use_case.execute(command)
    assert result.decision.outcome is SourceItemDeduplicationOutcome.AMBIGUOUS
    assert result.decision.reasons == ("multiple_canonical_targets_share_trusted_identifier",)


@pytest.mark.asyncio
async def test_missing_trusted_identity_requires_review():
    item = make_item()
    use_case, command, uow, _ = build(
        item,
        make_validation(item),
        source_identifier=None,
    )
    result = await use_case.execute(command)
    assert result.decision.outcome is SourceItemDeduplicationOutcome.REVIEW_REQUIRED
    assert result.decision.reasons == ("trusted_identity_evidence_missing",)
    uow.match_candidates.retrieve_for_source_item.assert_not_awaited()


@pytest.mark.asyncio
async def test_retry_reuses_persisted_candidate_observation_timestamp():
    item, target_item = make_item(), make_item()
    target = make_target(target_item)
    old_candidate = make_candidate(item, target)
    refreshed_candidate = make_candidate(item, target, at=datetime(2026, 12, 28, 12, 1, tzinfo=UTC))
    use_case, command, uow, _ = build(
        item,
        make_validation(item),
        target_items=(target_item,),
        target_identifiers=("DOE-FELLOWSHIP-2027",),
        candidates=(refreshed_candidate,),
        existing=(old_candidate,),
        targets=(target,),
    )
    await use_case.execute(command)
    persisted_decision = uow.source_item_deduplication_decisions.add_or_get.await_args.args[0]
    assert persisted_decision.candidates[0].candidate.retrieved_at == NOW
    uow.match_candidates.add.assert_not_awaited()
