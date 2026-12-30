"""Pre-canonical identity decision for a validated Source Item."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

from opportunity_agent.application.contracts.commands.evaluate_source_item_deduplication import (
    EvaluateSourceItemDeduplicationCommand,
)
from opportunity_agent.application.contracts.results.source_item_deduplication_results import (
    EvaluateSourceItemDeduplicationResult,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.application.ports.extractors.source_item_assertion_extractor import (
    SourceItemAssertionExtractor,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import CatalogUnitOfWork
from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.source_item_deduplication_candidate_evaluation import (  # noqa: E501
    SourceItemDeduplicationCandidateEvaluation,
)
from opportunity_agent.domain.matching.entities.source_item_deduplication_decision import (
    SourceItemDeduplicationDecision,
)
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.source_item_deduplication_outcome import (
    SourceItemDeduplicationOutcome,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.validation.value_objects.source_item_validation_status import (
    SourceItemValidationStatus,
)

_STRATEGY_VERSION = "source-item-precanonical-identity-v1"
_RETRIEVAL_VERSION = "source-item-precanonical-retrieval-v1"
_SIMILARITY_THRESHOLD = Decimal("0.35")
_MAX_CANDIDATES = 100
_TITLE_FIELD = "opportunity.title"
_ORGANIZER_FIELD = "opportunity.organizer"


@dataclass(slots=True)
class _IdentityFacts:
    """Explicit trusted identity claims and retrieval-only attributes."""

    values: dict[str, set[str]] = field(default_factory=lambda: dict[str, set[str]]())
    assertion_ids: dict[str, set[EntityId]] = field(
        default_factory=lambda: dict[str, set[EntityId]]()
    )
    conflicts: set[str] = field(default_factory=lambda: set[str]())
    title: str | None = None
    organizer: str | None = None

    @property
    def has_conflicts(self) -> bool:
        return bool(self.conflicts) or any(len(values) > 1 for values in self.values.values())

    @property
    def has_trusted_identity(self) -> bool:
        return bool(self.values) and not self.has_conflicts

    @property
    def claims(self) -> tuple[tuple[str, str], ...]:
        return tuple(
            sorted((path, value) for path, values in self.values.items() for value in values)
        )

    def ids(self, paths: set[str] | None = None) -> tuple[EntityId, ...]:
        selected = paths if paths is not None else set(self.assertion_ids)
        return tuple(
            sorted(
                {
                    identifier
                    for path in selected
                    for identifier in self.assertion_ids.get(path, set())
                },
                key=str,
            )
        )

    def merge(self, other: _IdentityFacts) -> None:
        for path, values in other.values.items():
            self.values.setdefault(path, set()).update(values)
        for path, identifiers in other.assertion_ids.items():
            self.assertion_ids.setdefault(path, set()).update(identifiers)
        self.conflicts.update(other.conflicts)
        if self.title is None:
            self.title = other.title
        if self.organizer is None:
            self.organizer = other.organizer


class EvaluateSourceItemDeduplication:
    """Append an evidence-backed identity decision without mutating the canonical catalog.

    A title/organizer candidate is never sufficient to link two records. Linking
    requires one unique current canonical target with the same explicit trusted ID.
    """

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        *,
        assertion_extractors: Mapping[str, SourceItemAssertionExtractor],
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._extractors = dict(assertion_extractors)
        self._clock = clock or (lambda: datetime.now(UTC))

    async def _facts(
        self,
        transaction: CatalogUnitOfWork,
        *,
        item: SourceItem,
        version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
    ) -> _IdentityFacts:
        facts = _IdentityFacts(title=item.title)
        extractor = self._extractors.get(item.provenance.connector_id)
        if extractor is None:
            return facts
        if item.version != version:
            raise InvariantViolation(
                "DEDUPLICATION_SOURCE_VERSION_MISMATCH",
                "Identity assertions must be read for the exact Source Item version.",
            )
        assessments = await transaction.source_assertions.list_assessments(
            source_item_id=item.source_item_id,
            source_item_version=version,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
        )
        for assessment in assessments:
            if assessment.field_path in extractor.trusted_identity_field_paths:
                if assessment.status is AssertionStatus.CONFLICTING:
                    facts.conflicts.add(assessment.field_path)
                    facts.assertion_ids.setdefault(assessment.field_path, set()).update(
                        assertion.assertion_id for assertion in assessment.assertions
                    )
                elif assessment.status is AssertionStatus.EXPLICIT:
                    for assertion in assessment.assertions:
                        if assertion.status is AssertionStatus.EXPLICIT and isinstance(
                            assertion.value, str
                        ):
                            value = assertion.value.strip()
                            if value:
                                facts.values.setdefault(assessment.field_path, set()).add(value)
                                facts.assertion_ids.setdefault(assessment.field_path, set()).add(
                                    assertion.assertion_id
                                )
            elif (
                assessment.field_path in {_TITLE_FIELD, _ORGANIZER_FIELD}
                and assessment.status is AssertionStatus.EXPLICIT
                and isinstance(assessment.value, str)
            ):
                value = assessment.value.strip()
                if value:
                    if assessment.field_path == _TITLE_FIELD and facts.title is None:
                        facts.title = value
                    elif assessment.field_path == _ORGANIZER_FIELD:
                        facts.organizer = value
        return facts

    async def _target_facts(
        self,
        transaction: CatalogUnitOfWork,
        *,
        opportunity_id: EntityId,
        version: int,
    ) -> tuple[_IdentityFacts | None, int]:
        opportunity = await transaction.opportunities.get_current(opportunity_id, for_update=True)
        if opportunity is None or opportunity.version.value != version:
            return None, 0
        aggregate = _IdentityFacts()
        loaded = 0
        for source_item_id in sorted(opportunity.source_item_ids, key=str):
            linked_version = await transaction.opportunities.get_linked_source_item_version(
                opportunity_id, source_item_id, opportunity_version=version
            )
            if linked_version is None:
                return None, loaded
            item = await transaction.source_items.get_version(source_item_id, linked_version)
            if item is None:
                return None, loaded
            extractor = self._extractors.get(item.provenance.connector_id)
            if extractor is None:
                continue
            aggregate.merge(
                await self._facts(
                    transaction,
                    item=item,
                    version=linked_version,
                    analyzer_version=extractor.analyzer_version,
                    prompt_version=extractor.prompt_version,
                    schema_version=extractor.schema_version,
                )
            )
            loaded += 1
        return aggregate, loaded

    @staticmethod
    def _compare(
        source: _IdentityFacts,
        target: _IdentityFacts,
    ) -> tuple[MatchOutcome, tuple[MatchBasis, ...], str]:
        if source.has_conflicts or target.has_conflicts:
            paths = source.conflicts | target.conflicts
            paths.update(path for path, values in source.values.items() if len(values) > 1)
            paths.update(path for path, values in target.values.items() if len(values) > 1)
            ids = tuple(sorted(set(source.ids(paths)) | set(target.ids(paths)), key=str))
            basis = (
                (
                    MatchBasis(
                        criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                        assertion_ids=ids,
                        explanation=(
                            "Conflicting explicit values exist for a trusted identity field."
                        ),
                    ),
                )
                if ids
                else ()
            )
            return (
                MatchOutcome.UNCERTAIN_MATCH,
                basis,
                "Conflicting trusted identity assertions prevent an automatic decision.",
            )

        common = set(source.values) & set(target.values)
        if not common:
            ids = tuple(sorted(set(source.ids()) | set(target.ids()), key=str))
            basis = (
                (
                    MatchBasis(
                        criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                        assertion_ids=ids,
                        explanation=(
                            "No comparable trusted identity field is explicit on both sides."
                        ),
                    ),
                )
                if ids
                else ()
            )
            return (
                MatchOutcome.UNCERTAIN_MATCH,
                basis,
                "No common explicit trusted identity field is available.",
            )

        same: set[str] = set()
        distinct: set[str] = set()
        for path in common:
            left, right = source.values[path], target.values[path]
            if len(left) != 1 or len(right) != 1:
                ids = tuple(sorted(set(source.ids({path})) | set(target.ids({path})), key=str))
                basis = (
                    (
                        MatchBasis(
                            criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                            assertion_ids=ids,
                            explanation=(
                                "A trusted identity field contains multiple explicit values."
                            ),
                        ),
                    )
                    if ids
                    else ()
                )
                return (
                    MatchOutcome.UNCERTAIN_MATCH,
                    basis,
                    "Multiple trusted identifier values prevent safe comparison.",
                )
            (same if left == right else distinct).add(path)

        ids = tuple(sorted(set(source.ids(common)) | set(target.ids(common)), key=str))
        if same and distinct:
            basis = (
                MatchBasis(
                    criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                    assertion_ids=ids,
                    explanation="Trusted identity fields disagree with one another.",
                ),
            )
            return (
                MatchOutcome.UNCERTAIN_MATCH,
                basis,
                "Trusted identity signals are inconsistent across fields.",
            )
        if same:
            basis = (
                MatchBasis(
                    criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
                    assertion_ids=ids,
                    explanation=(
                        "Both Source Item groups carry the same explicit trusted identity value."
                    ),
                ),
            )
            return (
                MatchOutcome.SAME_OPPORTUNITY,
                basis,
                "A shared trusted identifier supports linking to this canonical opportunity.",
            )
        basis = (
            MatchBasis(
                criterion=MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
                assertion_ids=ids,
                explanation=(
                    "The Source Item and canonical opportunity have different explicit "
                    "trusted identity values."
                ),
            ),
        )
        return (
            MatchOutcome.DISTINCT_OPPORTUNITY,
            basis,
            "Different explicit trusted identifiers establish that this candidate is distinct.",
        )

    @staticmethod
    def _evaluation_key(
        *,
        source_item_id: EntityId,
        source_item_version: int,
        validation_key: str,
        evaluations: tuple[SourceItemDeduplicationCandidateEvaluation, ...],
        outcome: SourceItemDeduplicationOutcome,
        selected_id: EntityId | None,
    ) -> str:
        payload = {
            "source_item_id": str(source_item_id),
            "source_item_version": source_item_version,
            "validation_key": validation_key,
            "strategy": _STRATEGY_VERSION,
            "outcome": outcome.value,
            "selected_id": str(selected_id) if selected_id else None,
            "candidates": [
                {
                    "opportunity_id": str(item.candidate.opportunity_id),
                    "opportunity_version": item.candidate.opportunity_version.value,
                    "methods": sorted(method.value for method in item.candidate.retrieval_methods),
                    "score": str(item.candidate.retrieval_score)
                    if item.candidate.retrieval_score is not None
                    else None,
                    "outcome": item.outcome.value if item.outcome is not None else None,
                    "assertions": sorted(
                        str(identifier)
                        for basis in item.basis
                        for identifier in basis.assertion_ids
                    ),
                }
                for item in evaluations
            ],
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    async def execute(
        self,
        command: EvaluateSourceItemDeduplicationCommand,
    ) -> EvaluateSourceItemDeduplicationResult:
        at = command.evaluated_at or self._clock()
        if at.tzinfo is None or at.utcoffset() is None:
            raise ValueError("Source-item deduplication timestamp must be timezone-aware.")
        if type(command.source_item_version) is not int or command.source_item_version < 1:
            raise ValueError("Source-item deduplication version must be positive.")

        async with self._unit_of_work as transaction:
            item = await transaction.source_items.get_current(
                command.source_item_id, for_update=True
            )
            if item is None:
                raise ApplicationResourceNotFound("SourceItem", str(command.source_item_id))
            if item.version != command.source_item_version:
                raise InvariantViolation(
                    "SOURCE_ITEM_DEDUPLICATION_STALE_VERSION",
                    "The requested Source Item version is no longer current.",
                )
            validation = await transaction.source_item_validation_assessments.get_by_evaluation_key(
                command.validation_evaluation_key
            )
            if validation is None:
                raise ApplicationResourceNotFound(
                    "SourceItemValidationAssessment", command.validation_evaluation_key
                )
            if (
                validation.source_item_id != item.source_item_id
                or validation.source_item_version != item.version
            ):
                raise InvariantViolation(
                    "SOURCE_ITEM_DEDUPLICATION_VALIDATION_MISMATCH",
                    "The validation assessment must refer to the exact Source Item version.",
                )

            evaluations: tuple[SourceItemDeduplicationCandidateEvaluation, ...] = ()
            selected_id: EntityId | None = None
            selected_version = None
            reasons: tuple[str, ...] = ()

            if validation.status is not SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION:
                outcome = SourceItemDeduplicationOutcome.REVIEW_REQUIRED
                reasons = {
                    SourceItemValidationStatus.NO_APPROVED_PROFILE: (
                        "no_approved_validation_profile",
                    ),
                    SourceItemValidationStatus.NEEDS_REVIEW: (
                        "source_item_validation_needs_review",
                    ),
                    SourceItemValidationStatus.INSUFFICIENT_EVIDENCE: (
                        "source_item_validation_evidence_insufficient",
                    ),
                }.get(validation.status, ("source_item_validation_not_accepted",))
            else:
                extractor = self._extractors.get(item.provenance.connector_id)
                source = await self._facts(
                    transaction,
                    item=item,
                    version=item.version,
                    analyzer_version=validation.analyzer_version,
                    prompt_version=validation.prompt_version,
                    schema_version=validation.schema_version,
                )
                if source.has_conflicts:
                    outcome = SourceItemDeduplicationOutcome.REVIEW_REQUIRED
                    reasons = ("source_trusted_identity_conflicting",)
                elif not source.has_trusted_identity or extractor is None:
                    outcome = SourceItemDeduplicationOutcome.REVIEW_REQUIRED
                    reasons = ("trusted_identity_evidence_missing",)
                else:
                    retrieved = await transaction.match_candidates.retrieve_for_source_item(
                        source_item_id=item.source_item_id,
                        source_item_version=item.version,
                        title=source.title or item.title or "",
                        category=validation.candidate_category,
                        organizer=source.organizer,
                        trusted_identity_claims=source.claims,
                        retrieved_at=at,
                        retrieval_version=_RETRIEVAL_VERSION,
                        similarity_threshold=_SIMILARITY_THRESHOLD,
                        limit=_MAX_CANDIDATES,
                    )
                    known = await transaction.match_candidates.list_for_source_item(
                        item.source_item_id, item.version
                    )
                    known_by_key = {
                        (candidate.identity_key, candidate.retrieval_version): candidate
                        for candidate in known
                    }
                    stable_candidates: list[MatchCandidate] = []
                    for candidate in retrieved:
                        if (
                            candidate.source_item_id != item.source_item_id
                            or candidate.source_item_version != item.version
                        ):
                            raise InvariantViolation(
                                "INVALID_PRECANONICAL_MATCH_CANDIDATE",
                                "Candidate retrieval returned another Source Item version.",
                            )
                        key = (candidate.identity_key, candidate.retrieval_version)
                        stable = known_by_key.get(key)
                        if stable is None:
                            await transaction.match_candidates.add(candidate)
                            stable = candidate
                            known_by_key[key] = stable
                        stable_candidates.append(stable)

                    results: list[SourceItemDeduplicationCandidateEvaluation] = []
                    for candidate in sorted(
                        stable_candidates, key=lambda item: str(item.opportunity_id)
                    ):
                        target, compared = await self._target_facts(
                            transaction,
                            opportunity_id=candidate.opportunity_id,
                            version=candidate.opportunity_version.value,
                        )
                        if target is None or compared == 0:
                            results.append(
                                SourceItemDeduplicationCandidateEvaluation(
                                    candidate=candidate,
                                    outcome=None,
                                    basis=(),
                                    rationale=(
                                        "The canonical candidate or its linked source snapshot "
                                        "changed during retrieval."
                                    ),
                                )
                            )
                        else:
                            target_outcome, basis, rationale = self._compare(source, target)
                            results.append(
                                SourceItemDeduplicationCandidateEvaluation(
                                    candidate=candidate,
                                    outcome=target_outcome,
                                    basis=basis,
                                    rationale=rationale,
                                )
                            )
                    evaluations = tuple(results)

                    if len(retrieved) >= _MAX_CANDIDATES:
                        outcome = SourceItemDeduplicationOutcome.AMBIGUOUS
                        reasons = ("candidate_retrieval_limit_reached",)
                    else:
                        same = tuple(
                            e for e in evaluations if e.outcome is MatchOutcome.SAME_OPPORTUNITY
                        )
                        unresolved = tuple(
                            e
                            for e in evaluations
                            if e.outcome in {None, MatchOutcome.UNCERTAIN_MATCH}
                        )
                        if len(same) == 1 and not unresolved:
                            selected_id = same[0].candidate.opportunity_id
                            selected_version = same[0].candidate.opportunity_version
                            outcome = SourceItemDeduplicationOutcome.LINK_TO_EXISTING
                        elif len(same) > 1:
                            outcome = SourceItemDeduplicationOutcome.AMBIGUOUS
                            reasons = ("multiple_canonical_targets_share_trusted_identifier",)
                        elif unresolved:
                            outcome = SourceItemDeduplicationOutcome.AMBIGUOUS
                            reasons = ("candidate_identity_unresolved",)
                        else:
                            outcome = SourceItemDeduplicationOutcome.CREATE_NEW
                            reasons = (
                                ("no_existing_canonical_candidate_found",)
                                if not evaluations
                                else ("all_retrieved_candidates_are_distinct",)
                            )

            key = self._evaluation_key(
                source_item_id=item.source_item_id,
                source_item_version=item.version,
                validation_key=validation.evaluation_key,
                evaluations=evaluations,
                outcome=outcome,
                selected_id=selected_id,
            )
            decision = SourceItemDeduplicationDecision.create(
                evaluation_key=key,
                source_item_id=item.source_item_id,
                source_item_version=item.version,
                validation_assessment_id=validation.assessment_id,
                outcome=outcome,
                candidates=evaluations,
                selected_opportunity_id=selected_id,
                selected_opportunity_version=selected_version,
                strategy_version=_STRATEGY_VERSION,
                evaluated_at=at,
                reasons=reasons,
            )
            persisted, created = await transaction.source_item_deduplication_decisions.add_or_get(
                decision
            )
            await transaction.commit()

        return EvaluateSourceItemDeduplicationResult(decision=persisted, created=created)


__all__ = ["EvaluateSourceItemDeduplication"]
