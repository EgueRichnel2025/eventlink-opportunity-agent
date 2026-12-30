"""Conservative pre-canonical validation policy for one immutable Source Item version."""

import hashlib
import json
from collections.abc import Collection
from datetime import datetime

from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    FieldAssertionAssessment,
)
from opportunity_agent.domain.assertions.entities.source_field_assessment import (
    SourceFieldAssessment,
)
from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.validation.entities.opportunity_validation_assessment import (
    OpportunityFieldEvidenceAssessment,
)
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)
from opportunity_agent.domain.validation.entities.source_item_validation_assessment import (
    SourceItemValidationAssessment,
)
from opportunity_agent.domain.validation.policies.opportunity_validation_policy import (
    OpportunityValidationPolicy,
)
from opportunity_agent.domain.validation.policies.scholarship_applicant_scope_policy import (
    ScholarshipApplicantScopePolicy,
)
from opportunity_agent.domain.validation.value_objects.source_item_validation_status import (
    SourceItemValidationStatus,
)
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)


class SourceItemValidationPolicy:
    """Evaluate a single publication without creating or requiring a canonical opportunity.

    Acceptance is intentionally stricter than classification: every required field must
    have explicit evidence authorized for this source/category/field, and no field may
    remain conflicting. This policy does not decide whether the source item is a duplicate.
    """

    VERSION = "source-item-evidence-validation-v7-scholarship-scope"

    @classmethod
    def evaluate(
        cls,
        *,
        source_item: SourceItem,
        candidate_category: str,
        context_key: str,
        source_assessments: tuple[SourceFieldAssessment, ...],
        validation_profile: OpportunityValidationProfileRevision | None,
        source_authorization_version: int | None,
        authoritative_field_paths: Collection[str],
        evaluated_at: datetime,
    ) -> SourceItemValidationAssessment:
        """Return a durable per-source decision bound to its exact inputs."""
        if evaluated_at.tzinfo is None or evaluated_at.utcoffset() is None:
            raise InvalidValueObject("Source-item validation timestamp must be timezone-aware.")
        category = candidate_category.strip().casefold()
        normalized_context = context_key.strip().casefold()
        if not category:
            raise InvalidValueObject("Candidate category must not be blank.")
        if not normalized_context:
            raise InvalidValueObject("Validation context must not be blank.")
        if source_authorization_version is not None and (
            type(source_authorization_version) is not int or source_authorization_version < 1
        ):
            raise InvalidValueObject("Source authorization version must be positive.")

        batches = tuple(source_assessments)
        if not batches:
            raise InvariantViolation(
                "SOURCE_ITEM_VALIDATION_ASSERTION_BATCH_REQUIRED",
                "Source-item validation requires a persisted extraction batch.",
            )
        if any(type(item) is not SourceFieldAssessment for item in batches):
            raise InvalidValueObject("Source-item validation requires source-field assessments.")
        if any(
            item.source_item_id != source_item.source_item_id
            or item.source_item_version != source_item.version
            for item in batches
        ):
            raise InvariantViolation(
                "SOURCE_ITEM_VALIDATION_EXTRACTION_SOURCE_MISMATCH",
                "Every extraction outcome must belong to the exact source-item version.",
            )
        batch_versions = {
            (item.analyzer_version, item.prompt_version, item.schema_version) for item in batches
        }
        if len(batch_versions) != 1:
            raise InvariantViolation(
                "SOURCE_ITEM_VALIDATION_MULTIPLE_EXTRACTION_BATCHES",
                "One source-item decision must use exactly one analyzer/prompt/schema batch.",
            )
        if len({item.assessment.field_path for item in batches}) != len(batches):
            raise InvariantViolation(
                "SOURCE_ITEM_VALIDATION_DUPLICATE_FIELD",
                "The source extraction batch cannot repeat a field path.",
            )
        analyzer_version, prompt_version, schema_version = next(iter(batch_versions))
        authoritative = frozenset(path.strip() for path in authoritative_field_paths)
        if any(not path for path in authoritative):
            raise InvalidValueObject("Authoritative field paths must not be blank.")

        if validation_profile is None:
            evaluation_key = cls._evaluation_key(
                source_item=source_item,
                category=category,
                context_key=normalized_context,
                analyzer_version=analyzer_version,
                prompt_version=prompt_version,
                schema_version=schema_version,
                source_authorization_version=source_authorization_version,
                profile_id=None,
                profile_revision=None,
            )
            return SourceItemValidationAssessment.create(
                source_item_id=source_item.source_item_id,
                source_id=source_item.identity.source_id,
                source_item_version=source_item.version,
                candidate_category=category,
                context_key=normalized_context,
                status=SourceItemValidationStatus.NO_APPROVED_PROFILE,
                policy_version=cls.VERSION,
                analyzer_version=analyzer_version,
                prompt_version=prompt_version,
                schema_version=schema_version,
                source_authorization_version=source_authorization_version,
                validation_profile_id=None,
                validation_profile_revision=None,
                validation_profile_version=None,
                evaluated_at=evaluated_at,
                evaluation_key=evaluation_key,
                fields=(),
                reasons=("no_approved_profile",),
            )

        cls._validate_profile(
            profile=validation_profile,
            category=category,
            context_key=normalized_context,
            evaluated_at=evaluated_at,
        )
        rule_set = validation_profile.rule_set
        source_batches_by_path = {item.assessment.field_path: item for item in batches}
        for required_path in rule_set.required_fields:
            if required_path not in source_batches_by_path:
                source_batches_by_path[required_path] = SourceFieldAssessment(
                    source_item_id=source_item.source_item_id,
                    source_item_version=source_item.version,
                    analyzer_version=analyzer_version,
                    prompt_version=prompt_version,
                    schema_version=schema_version,
                    assessed_at=evaluated_at,
                    assessment=FieldAssertionAssessment(
                        field_path=required_path,
                        status=AssertionStatus.MISSING,
                        reason="required_field_not_extracted",
                    ),
                )

        all_paths = tuple(sorted(source_batches_by_path))
        field_results = tuple(
            OpportunityValidationPolicy.assess_field(
                field_path=field_path,
                batches=(source_batches_by_path[field_path],),
                required=field_path in rule_set.required_fields,
                critical=field_path in rule_set.critical_fields,
                authoritative_source_item_ids=(
                    frozenset({source_item.source_item_id})
                    if field_path in authoritative
                    else frozenset()
                ),
            )
            for field_path in all_paths
        )
        status, reasons = cls._overall_status(field_results)
        semantic_reason: str | None = None
        scholarship_fields = {
            ScholarshipApplicantScopePolicy.APPLICANT_TYPES_FIELD,
            ScholarshipApplicantScopePolicy.ELIGIBILITY_DESCRIPTION_FIELD,
        }
        if category == "scholarship" and scholarship_fields.issubset(set(rule_set.required_fields)):
            semantic_reason = ScholarshipApplicantScopePolicy.review_reason(
                applicant_types=(
                    source_batches_by_path[
                        ScholarshipApplicantScopePolicy.APPLICANT_TYPES_FIELD
                    ].assessment
                    if ScholarshipApplicantScopePolicy.APPLICANT_TYPES_FIELD
                    in source_batches_by_path
                    else None
                ),
                eligibility_description=(
                    source_batches_by_path[
                        ScholarshipApplicantScopePolicy.ELIGIBILITY_DESCRIPTION_FIELD
                    ].assessment
                    if ScholarshipApplicantScopePolicy.ELIGIBILITY_DESCRIPTION_FIELD
                    in source_batches_by_path
                    else None
                ),
            )
        if semantic_reason is not None:
            status = SourceItemValidationStatus.NEEDS_REVIEW
            reasons = tuple(dict.fromkeys((*reasons, semantic_reason)))
        evaluation_key = cls._evaluation_key(
            source_item=source_item,
            category=category,
            context_key=normalized_context,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
            source_authorization_version=source_authorization_version,
            profile_id=validation_profile.profile_id,
            profile_revision=validation_profile.revision,
            authoritative_field_paths=authoritative,
        )
        return SourceItemValidationAssessment.create(
            source_item_id=source_item.source_item_id,
            source_id=source_item.identity.source_id,
            source_item_version=source_item.version,
            candidate_category=category,
            context_key=normalized_context,
            status=status,
            policy_version=cls.VERSION,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
            source_authorization_version=source_authorization_version,
            validation_profile_id=validation_profile.profile_id,
            validation_profile_revision=validation_profile.revision,
            validation_profile_version=rule_set.version,
            evaluated_at=evaluated_at,
            evaluation_key=evaluation_key,
            fields=field_results,
            reasons=reasons,
        )

    @staticmethod
    def _validate_profile(
        *,
        profile: OpportunityValidationProfileRevision,
        category: str,
        context_key: str,
        evaluated_at: datetime,
    ) -> None:
        if type(profile) is not OpportunityValidationProfileRevision:
            raise InvalidValueObject("Source-item validation requires a profile revision.")
        if profile.status is not OpportunityValidationProfileStatus.APPROVED:
            raise InvariantViolation(
                "SOURCE_ITEM_VALIDATION_PROFILE_NOT_APPROVED",
                "Source-item validation requires an approved profile revision.",
            )
        if profile.reviewed_at is None or profile.reviewed_at > evaluated_at:
            raise InvariantViolation(
                "SOURCE_ITEM_VALIDATION_PROFILE_NOT_EFFECTIVE",
                "The profile must be approved at the source-item evaluation timestamp.",
            )
        if profile.rule_set.category != category or profile.context_key != context_key:
            raise InvariantViolation(
                "SOURCE_ITEM_VALIDATION_PROFILE_CONTEXT_MISMATCH",
                "The approved profile must match the candidate category and validation context.",
            )

    @staticmethod
    def _overall_status(
        fields: tuple[OpportunityFieldEvidenceAssessment, ...],
    ) -> tuple[SourceItemValidationStatus, tuple[str, ...]]:
        """Map evidence outcomes to conservative pre-deduplication decisions."""
        conflicts = tuple(item for item in fields if item.status is AssertionStatus.CONFLICTING)
        if conflicts:
            return (
                SourceItemValidationStatus.NEEDS_REVIEW,
                tuple(f"field_conflicting:{item.field_path}" for item in conflicts),
            )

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
            reasons: list[str] = []
            for item in critical_gaps:
                if item.status is AssertionStatus.MISSING:
                    reasons.append(f"critical_field_missing:{item.field_path}")
                elif item.status is AssertionStatus.INFERRED:
                    reasons.append(f"critical_field_not_explicit:{item.field_path}")
                else:
                    reasons.append(f"critical_field_not_authoritative:{item.field_path}")
            return SourceItemValidationStatus.NEEDS_REVIEW, tuple(reasons)

        required = tuple(item for item in fields if item.required)
        if required and all(
            item.status is AssertionStatus.EXPLICIT and item.has_authoritative_explicit_evidence
            for item in required
        ):
            return SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION, ()

        reasons = []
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
        if not reasons:
            reasons.append("required_evidence_insufficient")
        return SourceItemValidationStatus.INSUFFICIENT_EVIDENCE, tuple(reasons)

    @staticmethod
    def _evaluation_key(
        *,
        source_item: SourceItem,
        category: str,
        context_key: str,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
        source_authorization_version: int | None,
        profile_id: EntityId | None,
        profile_revision: int | None,
        authoritative_field_paths: frozenset[str] = frozenset(),
    ) -> str:
        payload = {
            "source_item_id": str(source_item.source_item_id),
            "source_id": str(source_item.identity.source_id),
            "source_item_version": source_item.version,
            "category": category,
            "context_key": context_key,
            "analyzer_version": analyzer_version,
            "prompt_version": prompt_version,
            "schema_version": schema_version,
            "source_authorization_version": source_authorization_version,
            "profile_id": str(profile_id) if profile_id is not None else None,
            "profile_revision": profile_revision,
            "authoritative_field_paths": sorted(authoritative_field_paths),
            "policy_version": SourceItemValidationPolicy.VERSION,
            "scholarship_applicant_scope_policy_version": (
                ScholarshipApplicantScopePolicy.VERSION if category == "scholarship" else None
            ),
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()


__all__ = ["SourceItemValidationPolicy"]
