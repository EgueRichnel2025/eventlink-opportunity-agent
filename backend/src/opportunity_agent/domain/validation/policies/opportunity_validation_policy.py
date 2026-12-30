"""Conservative, deterministic aggregation of source-versioned field evidence."""

import re
from collections import defaultdict
from collections.abc import Mapping
from datetime import datetime
from uuid import UUID

from opportunity_agent.domain.assertions.entities.source_field_assessment import (
    SourceFieldAssessment,
)
from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_assessment import (
    OpportunityFieldEvidenceAssessment,
    OpportunityValidationAssessment,
)
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)
from opportunity_agent.domain.validation.entities.opportunity_validation_rule_set import (
    OpportunityValidationRuleSet,
)
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)
from opportunity_agent.domain.validation.value_objects.validation_status import (
    OpportunityValidationStatus,
)

_POLICY_VERSION = "opportunity-evidence-assessment-v1"
_FIELD_PATH = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*$")


class OpportunityValidationPolicy:
    """Evaluate evidence without inferring source authority, freshness, or eligibility.

    The caller supplies a versioned rule set for the opportunity category and a separate
    list of source-item IDs authorized as authoritative for each field. Authority is never
    inferred from a connector ID, hostname, or acquisition permission. Only linked current
    source-item versions should be supplied. Historical versions are not ranked here;
    differing explicit values remain a conflict until another policy resolves freshness.
    """

    VERSION = _POLICY_VERSION

    @classmethod
    def evaluate(
        cls,
        *,
        opportunity_id: EntityId,
        opportunity_version: int,
        source_assessments: tuple[SourceFieldAssessment, ...],
        rule_set: OpportunityValidationRuleSet,
        authoritative_source_item_ids_by_field: Mapping[str, frozenset[EntityId]],
        validation_profile: OpportunityValidationProfileRevision | None = None,
        evaluated_at: datetime,
    ) -> OpportunityValidationAssessment:
        """Return a field-by-field coverage assessment for one canonical version."""
        if evaluated_at.tzinfo is None or evaluated_at.utcoffset() is None:
            raise InvalidValueObject("Validation evaluation timestamp must be timezone-aware.")
        if type(opportunity_version) is not int or opportunity_version < 1:
            raise InvalidValueObject("Validation opportunity version must be positive.")

        if type(rule_set) is not OpportunityValidationRuleSet:
            raise InvalidValueObject("Validation requires a category-specific rule set.")
        if validation_profile is not None:
            if type(validation_profile) is not OpportunityValidationProfileRevision:
                raise InvalidValueObject("Validation profile must be a domain profile revision.")
            if validation_profile.status is not OpportunityValidationProfileStatus.APPROVED:
                raise InvariantViolation(
                    "VALIDATION_PROFILE_NOT_APPROVED",
                    "Evidence assessment requires an approved validation profile revision.",
                )
            if (
                validation_profile.reviewed_at is None
                or validation_profile.reviewed_at > evaluated_at
            ):
                raise InvariantViolation(
                    "VALIDATION_PROFILE_NOT_EFFECTIVE_AT_EVALUATION",
                    "The validation profile approval must be effective at the "
                    "assessment timestamp.",
                )
            if validation_profile.rule_set != rule_set:
                raise InvariantViolation(
                    "VALIDATION_PROFILE_RULE_SET_MISMATCH",
                    "The supplied rule set must exactly match the approved profile revision.",
                )
        authority_by_field: dict[str, frozenset[EntityId]] = {}
        for field_path, source_ids in authoritative_source_item_ids_by_field.items():
            normalized_path = field_path.strip()
            if not _FIELD_PATH.fullmatch(normalized_path):
                raise InvalidValueObject(
                    "Authoritative source mapping must use normalized dotted field paths."
                )
            if type(source_ids) is not frozenset:
                raise InvalidValueObject(
                    "Authoritative source-item IDs must be supplied as a frozenset per field."
                )
            if any(type(source_id) is not UUID for source_id in source_ids):
                raise InvalidValueObject("Authoritative source IDs must be entity identifiers.")
            authority_by_field[normalized_path] = source_ids

        batches = tuple(source_assessments)
        if any(type(batch) is not SourceFieldAssessment for batch in batches):
            raise InvalidValueObject("Validation requires source field assessment records.")
        cls._ensure_unique_batches(batches)

        by_field: dict[str, list[SourceFieldAssessment]] = defaultdict(list)
        for batch in batches:
            by_field[batch.assessment.field_path].append(batch)

        all_fields = tuple(sorted(set(rule_set.required_fields).union(by_field)))
        if not set(authority_by_field).issubset(all_fields):
            raise InvalidValueObject(
                "Authoritative source mapping references a field outside the rule set "
                "and source assessments."
            )
        field_results = tuple(
            cls.assess_field(
                field_path=field_path,
                batches=tuple(by_field.get(field_path, ())),
                required=field_path in rule_set.required_fields,
                critical=field_path in rule_set.critical_fields,
                authoritative_source_item_ids=authority_by_field.get(field_path, frozenset()),
            )
            for field_path in all_fields
        )
        status, reasons = cls._overall_status(field_results)
        return OpportunityValidationAssessment.create(
            opportunity_id=opportunity_id,
            opportunity_version=opportunity_version,
            status=status,
            rule_set_category=rule_set.category,
            rule_set_version=rule_set.version,
            policy_version=cls.VERSION,
            evaluated_at=evaluated_at,
            fields=field_results,
            reasons=reasons,
            validation_profile_id=(validation_profile.profile_id if validation_profile else None),
            validation_profile_revision=(
                validation_profile.revision if validation_profile else None
            ),
            validation_profile_context_key=(
                validation_profile.context_key if validation_profile else None
            ),
        )

    @staticmethod
    def _ensure_unique_batches(batches: tuple[SourceFieldAssessment, ...]) -> None:
        identities = [
            (
                batch.source_item_id,
                batch.source_item_version,
                batch.analyzer_version,
                batch.prompt_version,
                batch.schema_version,
                batch.assessment.field_path,
            )
            for batch in batches
        ]
        if len(set(identities)) != len(identities):
            raise InvariantViolation(
                "DUPLICATE_OPPORTUNITY_VALIDATION_SOURCE_FIELD",
                "A source version and extraction build cannot assess the same field twice.",
            )

    @staticmethod
    def assess_field(
        *,
        field_path: str,
        batches: tuple[SourceFieldAssessment, ...],
        required: bool,
        critical: bool,
        authoritative_source_item_ids: frozenset[EntityId],
    ) -> OpportunityFieldEvidenceAssessment:
        """Aggregate exact field assertions and field-scoped authoritative provenance."""
        source_item_ids = tuple(dict.fromkeys(batch.source_item_id for batch in batches))
        assessments = tuple(batch.assessment for batch in batches)
        assertions = tuple(
            assertion for assessment in assessments for assertion in assessment.assertions
        )
        assertion_ids = tuple(dict.fromkeys(item.assertion_id for item in assertions))
        evidence_ids = tuple(
            dict.fromkeys(
                evidence.evidence_id for assertion in assertions for evidence in assertion.evidence
            )
        )
        explicit_assertions = tuple(
            item for item in assertions if item.status is AssertionStatus.EXPLICIT
        )
        inferred_assertions = tuple(
            item for item in assertions if item.status is AssertionStatus.INFERRED
        )
        explicit_values = {item.value for item in explicit_assertions}
        source_conflict = any(
            assessment.status is AssertionStatus.CONFLICTING for assessment in assessments
        )

        if source_conflict or len(explicit_values) > 1:
            status = AssertionStatus.CONFLICTING
            reason = "conflicting_explicit_values"
            authoritative = False
        elif explicit_assertions:
            status = AssertionStatus.EXPLICIT
            reason = None
            authoritative = any(
                item.source_item_id in authoritative_source_item_ids for item in explicit_assertions
            )
        elif inferred_assertions:
            status = AssertionStatus.INFERRED
            reason = "inferred_value_is_not_explicit_evidence"
            authoritative = False
        else:
            status = AssertionStatus.MISSING
            missing_reasons = tuple(
                assessment.reason for assessment in assessments if assessment.reason is not None
            )
            reason = (
                "; ".join(dict.fromkeys(missing_reasons))
                if missing_reasons
                else "field_not_assessed"
            )
            authoritative = False

        return OpportunityFieldEvidenceAssessment(
            field_path=field_path,
            status=status,
            required=required,
            critical=critical,
            source_item_ids=source_item_ids,
            assertion_ids=assertion_ids,
            evidence_ids=evidence_ids,
            has_authoritative_explicit_evidence=authoritative,
            reason=reason,
        )

    @staticmethod
    def _overall_status(
        fields: tuple[OpportunityFieldEvidenceAssessment, ...],
    ) -> tuple[OpportunityValidationStatus, tuple[str, ...]]:
        reasons: list[str] = []
        critical_conflicts = tuple(
            item for item in fields if item.critical and item.status is AssertionStatus.CONFLICTING
        )
        if critical_conflicts:
            reasons.extend(
                f"critical_field_conflicting:{item.field_path}" for item in critical_conflicts
            )
            return OpportunityValidationStatus.CONFLICTING, tuple(reasons)

        conflicts = tuple(item for item in fields if item.status is AssertionStatus.CONFLICTING)
        if conflicts:
            reasons.extend(f"field_conflicting:{item.field_path}" for item in conflicts)

        required = tuple(item for item in fields if item.required)
        supported = tuple(
            item
            for item in required
            if item.status in {AssertionStatus.EXPLICIT, AssertionStatus.INFERRED}
        )
        if not supported and not conflicts:
            return OpportunityValidationStatus.UNVERIFIED, ("no_required_field_evidence_available",)

        critical_gaps = tuple(
            item
            for item in fields
            if item.critical
            and (
                item.status is not AssertionStatus.EXPLICIT
                or not item.has_authoritative_explicit_evidence
            )
        )
        if critical_gaps:
            for item in critical_gaps:
                if item.status is AssertionStatus.MISSING:
                    reasons.append(f"critical_field_missing:{item.field_path}")
                elif item.status is AssertionStatus.INFERRED:
                    reasons.append(f"critical_field_not_explicit:{item.field_path}")
                elif item.status is AssertionStatus.EXPLICIT:
                    reasons.append(f"critical_field_not_authoritative:{item.field_path}")
                else:
                    reasons.append(f"critical_field_requires_review:{item.field_path}")
            return OpportunityValidationStatus.REVIEW_REQUIRED, tuple(reasons)

        if (
            required
            and all(
                item.status is AssertionStatus.EXPLICIT and item.has_authoritative_explicit_evidence
                for item in required
            )
            and not conflicts
        ):
            return OpportunityValidationStatus.VERIFIED, ()

        for item in required:
            if item.status is AssertionStatus.MISSING:
                reasons.append(f"required_field_missing:{item.field_path}")
            elif item.status is AssertionStatus.INFERRED:
                reasons.append(f"required_field_inferred:{item.field_path}")
            elif (
                item.status is AssertionStatus.EXPLICIT
                and not item.has_authoritative_explicit_evidence
            ):
                reasons.append(f"required_field_not_authoritative:{item.field_path}")

        if conflicts:
            return OpportunityValidationStatus.REVIEW_REQUIRED, tuple(reasons)
        return OpportunityValidationStatus.PARTIALLY_VERIFIED, tuple(reasons)


__all__ = ["OpportunityValidationPolicy"]
