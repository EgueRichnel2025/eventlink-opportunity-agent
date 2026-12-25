"""Evaluate retrieval candidates only from explicit, version-bound identity assertions."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands.evaluate_opportunity_match_candidate import (
    EvaluateOpportunityMatchCandidateCommand,
)
from opportunity_agent.application.contracts.results.opportunity_match_evaluation_results import (
    EvaluateOpportunityMatchCandidateResult,
    OpportunityMatchEvaluationStatus,
)
from opportunity_agent.application.ports.extractors.source_item_assertion_extractor import (
    SourceItemAssertionExtractor,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import CatalogUnitOfWork
from opportunity_agent.application.ports.transactions.source_assertion_unit_of_work import (
    SourceAssertionUnitOfWork,
)
from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    FieldAssertionAssessment,
)
from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_items.entities.source_item import SourceItem

_TITLE_FIELD = "opportunity.title"


@dataclass(slots=True)
class _IdentityFacts:
    identifier_values: set[str] = field(default_factory=lambda: set[str]())
    identifier_assertion_ids: list[EntityId] = field(default_factory=lambda: list[EntityId]())
    identifier_assertion_ids_by_value: dict[str, list[EntityId]] = field(
        default_factory=lambda: dict[str, list[EntityId]]()
    )
    conflicting_identifier_assertion_ids: list[EntityId] = field(
        default_factory=lambda: list[EntityId]()
    )
    has_conflicting_identifier_assessment: bool = False
    title_assertion_ids: list[EntityId] = field(default_factory=lambda: list[EntityId]())
    source_item_count: int = 0

    def conflicting_assertion_ids(self) -> tuple[EntityId, ...]:
        """Return every assertion that contributes to an internal identity conflict."""
        assertion_ids = list(self.conflicting_identifier_assertion_ids)
        for values in self.identifier_assertion_ids_by_value.values():
            assertion_ids.extend(values)
        return tuple(assertion_ids)


class EvaluateOpportunityMatchCandidate:
    """Produce an auditable suggestion without recording a decision or merging records.

    Only fields explicitly declared trusted by a source extractor may establish identity.
    In the current source registry, that is the official Grants.gov opportunity number.
    Titles from supported sources can support UNCERTAIN_MATCH review but never prove sameness.
    Application open/close dates are deliberately not treated as occurrence windows.
    """

    def __init__(
        self,
        catalog_unit_of_work: CatalogUnitOfWork,
        source_assertion_unit_of_work: SourceAssertionUnitOfWork,
        assertion_extractors: Mapping[str, SourceItemAssertionExtractor],
    ) -> None:
        self._catalog_unit_of_work = catalog_unit_of_work
        self._source_assertion_unit_of_work = source_assertion_unit_of_work
        self._assertion_extractors = dict(assertion_extractors)

    async def _read_side_facts(
        self,
        source_items: tuple[tuple[SourceItem, int], ...],
    ) -> _IdentityFacts:
        facts = _IdentityFacts()
        async with self._source_assertion_unit_of_work as transaction:
            for source_item, source_version in source_items:
                if source_item.version != source_version:
                    raise InvariantViolation(
                        "MATCH_SOURCE_VERSION_MISMATCH",
                        "Identity evaluation must read the exact linked source-item version.",
                    )
                extractor = self._assertion_extractors.get(source_item.provenance.connector_id)
                if extractor is None:
                    continue
                facts.source_item_count += 1
                assessments = await transaction.source_assertions.list_assessments(
                    source_item_id=source_item.source_item_id,
                    source_item_version=source_version,
                    analyzer_version=extractor.analyzer_version,
                    prompt_version=extractor.prompt_version,
                    schema_version=extractor.schema_version,
                )
                self._accumulate_explicit_facts(
                    facts,
                    assessments,
                    trusted_identity_field_paths=extractor.trusted_identity_field_paths,
                )
        return facts

    @staticmethod
    def _accumulate_explicit_facts(
        facts: _IdentityFacts,
        assessments: tuple[FieldAssertionAssessment, ...],
        *,
        trusted_identity_field_paths: frozenset[str],
    ) -> None:
        relevant_field_paths = trusted_identity_field_paths | {_TITLE_FIELD}
        for assessment in assessments:
            if assessment.field_path not in relevant_field_paths:
                continue
            if assessment.status is AssertionStatus.CONFLICTING:
                if assessment.field_path in trusted_identity_field_paths:
                    facts.has_conflicting_identifier_assessment = True
                    facts.conflicting_identifier_assertion_ids.extend(
                        assertion.assertion_id for assertion in assessment.assertions
                    )
                elif assessment.field_path == _TITLE_FIELD:
                    facts.title_assertion_ids.extend(
                        assertion.assertion_id
                        for assertion in assessment.assertions
                        if assertion.status is AssertionStatus.EXPLICIT
                    )
                continue
            if assessment.status is not AssertionStatus.EXPLICIT:
                continue
            for assertion in assessment.assertions:
                if assertion.status is not AssertionStatus.EXPLICIT:
                    continue
                if not isinstance(assertion.value, str):
                    continue
                if assessment.field_path in trusted_identity_field_paths:
                    identifier = assertion.value.strip()
                    if not identifier:
                        continue
                    facts.identifier_values.add(identifier)
                    facts.identifier_assertion_ids.append(assertion.assertion_id)
                    facts.identifier_assertion_ids_by_value.setdefault(identifier, []).append(
                        assertion.assertion_id
                    )
                else:
                    facts.title_assertion_ids.append(assertion.assertion_id)

    async def _load_snapshot_sources(
        self,
        transaction: CatalogUnitOfWork,
        *,
        opportunity_id: EntityId,
        opportunity_version: int | None,
        source_item_ids: frozenset[EntityId],
        required_source_item_id: EntityId | None = None,
        required_source_item_version: int | None = None,
    ) -> tuple[tuple[SourceItem, int], ...] | None:
        items: list[tuple[SourceItem, int]] = []
        for source_item_id in sorted(source_item_ids, key=str):
            source_version = await transaction.opportunities.get_linked_source_item_version(
                opportunity_id,
                source_item_id,
                opportunity_version=opportunity_version,
            )
            if source_version is None:
                return None
            if source_item_id == required_source_item_id and (
                required_source_item_version is None
                or source_version != required_source_item_version
            ):
                return None
            source_item = await transaction.source_items.get_version(
                source_item_id,
                source_version,
            )
            if source_item is None:
                return None
            items.append((source_item, source_version))
        return tuple(items)

    async def execute(
        self,
        command: EvaluateOpportunityMatchCandidateCommand,
    ) -> EvaluateOpportunityMatchCandidateResult:
        candidate = command.candidate
        source_opportunity = command.source_opportunity
        if candidate.source_item_id not in source_opportunity.source_item_ids:
            raise InvariantViolation(
                "MATCH_CANDIDATE_SOURCE_NOT_LINKED",
                "The source opportunity must include the candidate's source item.",
            )
        if candidate.opportunity_id == source_opportunity.opportunity_id:
            raise InvalidValueObject("A candidate cannot compare an opportunity with itself.")
        evaluated_at = command.evaluated_at or datetime.now(UTC)
        if evaluated_at.tzinfo is None or evaluated_at.utcoffset() is None:
            raise InvalidValueObject("Match evaluation timestamp must be timezone-aware.")

        async with self._catalog_unit_of_work as transaction:
            current_source = await transaction.opportunities.get_current(
                source_opportunity.opportunity_id
            )
            target_version = await transaction.opportunities.get_version(
                candidate.opportunity_id,
                candidate.opportunity_version.value,
            )
            current_target = await transaction.opportunities.get_current(candidate.opportunity_id)
            if (
                current_source is None
                or current_source.version != source_opportunity.version
                or target_version is None
                or current_target is None
                or current_target.version != candidate.opportunity_version
            ):
                return EvaluateOpportunityMatchCandidateResult(
                    candidate=candidate,
                    status=OpportunityMatchEvaluationStatus.STALE_CANDIDATE,
                    suggested_outcome=None,
                    basis=(),
                    rationale=("A canonical version recorded by retrieval is no longer available."),
                    compared_source_item_count=0,
                )
            source_items = await self._load_snapshot_sources(
                transaction,
                opportunity_id=source_opportunity.opportunity_id,
                opportunity_version=None,
                source_item_ids=source_opportunity.source_item_ids,
                required_source_item_id=candidate.source_item_id,
                required_source_item_version=candidate.source_item_version,
            )
            target_items = await self._load_snapshot_sources(
                transaction,
                opportunity_id=target_version.opportunity_id,
                opportunity_version=candidate.opportunity_version.value,
                source_item_ids=target_version.source_item_ids,
            )
            if source_items is None or target_items is None:
                return EvaluateOpportunityMatchCandidateResult(
                    candidate=candidate,
                    status=OpportunityMatchEvaluationStatus.STALE_CANDIDATE,
                    suggested_outcome=None,
                    basis=(),
                    rationale=(
                        "A source-item version linked to the evaluated canonical snapshot "
                        "is unavailable."
                    ),
                    compared_source_item_count=0,
                )
            source_facts = await self._read_side_facts(source_items)
            target_facts = await self._read_side_facts(target_items)

        all_identifiers = (
            source_facts.identifier_assertion_ids + target_facts.identifier_assertion_ids
        )
        internally_conflicting_facts = tuple(
            facts
            for facts in (source_facts, target_facts)
            if facts.has_conflicting_identifier_assessment or len(facts.identifier_values) > 1
        )
        if internally_conflicting_facts:
            conflicting_assertion_ids = tuple(
                sorted(
                    {
                        assertion_id
                        for facts in internally_conflicting_facts
                        for assertion_id in facts.conflicting_assertion_ids()
                    },
                    key=str,
                )
            )
            basis = (
                MatchBasis(
                    criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                    assertion_ids=conflicting_assertion_ids,
                    explanation=(
                        "At least one canonical snapshot contains multiple distinct explicit "
                        "values for a trusted identity field."
                    ),
                ),
            )
            return EvaluateOpportunityMatchCandidateResult(
                candidate=candidate,
                status=OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
                suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
                basis=basis,
                rationale=(
                    "A canonical snapshot contains conflicting explicit trusted identifiers. "
                    "The identity must remain unresolved; the values are preserved as evidence "
                    "and no merge or separation decision is proposed."
                ),
                compared_source_item_count=(
                    source_facts.source_item_count + target_facts.source_item_count
                ),
            )

        if len(source_facts.identifier_values) == 1 and len(target_facts.identifier_values) == 1:
            source_identifier = next(iter(source_facts.identifier_values))
            target_identifier = next(iter(target_facts.identifier_values))
            if source_identifier == target_identifier:
                basis = (
                    MatchBasis(
                        criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
                        assertion_ids=tuple(sorted(set(all_identifiers), key=str)),
                        explanation=(
                            "The two canonical snapshots contain the same explicit Grants.gov "
                            "opportunity identifier."
                        ),
                    ),
                )
                return EvaluateOpportunityMatchCandidateResult(
                    candidate=candidate,
                    status=OpportunityMatchEvaluationStatus.DECISIVE_SAME,
                    suggested_outcome=MatchOutcome.SAME_OPPORTUNITY,
                    basis=basis,
                    rationale=(
                        "A shared official opportunity identifier establishes the same opportunity."
                    ),
                    compared_source_item_count=(
                        source_facts.source_item_count + target_facts.source_item_count
                    ),
                )
            basis = (
                MatchBasis(
                    criterion=MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
                    assertion_ids=tuple(sorted(set(all_identifiers), key=str)),
                    explanation=(
                        "The two canonical snapshots contain different explicit Grants.gov "
                        "opportunity identifiers."
                    ),
                ),
            )
            return EvaluateOpportunityMatchCandidateResult(
                candidate=candidate,
                status=OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT,
                suggested_outcome=MatchOutcome.DISTINCT_OPPORTUNITY,
                basis=basis,
                rationale=(
                    "Different official opportunity identifiers establish distinct opportunities."
                ),
                compared_source_item_count=(
                    source_facts.source_item_count + target_facts.source_item_count
                ),
            )

        review_assertions = tuple(
            sorted(
                set(
                    source_facts.title_assertion_ids
                    + target_facts.title_assertion_ids
                    + all_identifiers
                ),
                key=str,
            )
        )
        if not review_assertions:
            return EvaluateOpportunityMatchCandidateResult(
                candidate=candidate,
                status=OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE,
                suggested_outcome=None,
                basis=(),
                rationale=(
                    "No explicit identity or title assertions are available for both "
                    "canonical snapshots; retrieval similarity is not decision evidence."
                ),
                compared_source_item_count=(
                    source_facts.source_item_count + target_facts.source_item_count
                ),
            )
        basis = (
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=review_assertions,
                explanation=(
                    "No single explicit official identifier is available on both sides; "
                    "the retrieval candidate requires review."
                ),
            ),
        )
        return EvaluateOpportunityMatchCandidateResult(
            candidate=candidate,
            status=OpportunityMatchEvaluationStatus.UNCERTAIN,
            suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
            basis=basis,
            rationale=(
                "Identity cannot be established from the explicit official identifiers "
                "available in the evaluated snapshots. Title similarity remains a retrieval "
                "signal only."
            ),
            compared_source_item_count=(
                source_facts.source_item_count + target_facts.source_item_count
            ),
        )
