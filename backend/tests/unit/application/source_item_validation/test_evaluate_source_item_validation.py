"""Tests for transactional evaluation of one pre-canonical Source Item."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Self

import pytest

from opportunity_agent.application.contracts.commands.evaluate_source_item_validation import (
    EvaluateSourceItemValidationCommand,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.application.use_cases.source_item_validation import (
    EvaluateSourceItemValidation,
)
from opportunity_agent.domain.assertions.entities.evidence import Evidence
from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    ExtractedAssertion,
    FieldAssertionAssessment,
)
from opportunity_agent.domain.assertions.entities.source_field_assessment import (
    SourceFieldAssessment,
)
from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.assertions.value_objects.evidence_locator import (
    EvidenceLocator,
    EvidenceLocatorKind,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.entities import (
    SourceAuthorization,
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects import (
    ApprovedScope,
    ApprovedUse,
    AuthoritativeFieldGrant,
    FieldAuthorityBasis,
    GovernanceStatus,
    SourceAccessMethod,
    SourceOperation,
)
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.domain.validation import (
    OpportunityValidationProfileRevision,
    OpportunityValidationRuleSet,
    SourceItemValidationStatus,
)

_NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
_BATCH = ("extractor-v1", "prompt-v1", "schema-v1")


def _source_item() -> SourceItem:
    source_id = new_entity_id()
    return SourceItem.create(
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="opportunity-001",
            canonical_url="https://organizer.example/opportunities/001",
        ),
        provenance=SourceProvenance(
            source_id=source_id,
            connector_id="official-api",
            original_url="https://organizer.example/opportunities/001",
            retrieved_at=_NOW,
        ),
        content_fingerprint="a" * 64,
        title="Research fellowship",
        normalized_text="Applications close 31 March 2027.",
    )


def _source_field(
    source_item: SourceItem,
    field_path: str,
    *,
    value: str | None = None,
    status: AssertionStatus = AssertionStatus.EXPLICIT,
) -> SourceFieldAssessment:
    if status is AssertionStatus.MISSING:
        field = FieldAssertionAssessment(
            field_path=field_path,
            status=status,
            reason="field_not_published",
        )
    else:
        evidence = Evidence.capture(
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            locator=EvidenceLocator(
                kind=EvidenceLocatorKind.JSON_POINTER,
                locator=f"/{field_path.replace('.', '/')}",
            ),
            observed_value=value or "observed value",
            at=_NOW,
        )
        assertion = ExtractedAssertion.create(
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            field_path=field_path,
            value=value or "observed value",
            status=status,
            evidence=(evidence,),
            confidence=Decimal("0.99"),
            analyzer_version=_BATCH[0],
            prompt_version=_BATCH[1],
            schema_version=_BATCH[2],
            extracted_at=_NOW,
            inference_rule="test-inference-v1" if status is AssertionStatus.INFERRED else None,
        )
        field = FieldAssertionAssessment(
            field_path=field_path,
            status=status,
            assertions=(assertion,),
        )
    return SourceFieldAssessment(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        analyzer_version=_BATCH[0],
        prompt_version=_BATCH[1],
        schema_version=_BATCH[2],
        assessed_at=_NOW,
        assessment=field,
    )


def _profile() -> OpportunityValidationProfileRevision:
    rule_set = OpportunityValidationRuleSet(
        category="scholarship",
        version="scholarship-v1",
        required_fields=("opportunity.title", "application.deadline"),
        critical_fields=("opportunity.title",),
    )
    draft = OpportunityValidationProfileRevision.create_draft(
        rule_set=rule_set,
        context_key="general",
        at=_NOW - timedelta(days=3),
        actor_reference="test-owner",
        reason="Create a profile for a use-case test.",
    )
    submitted = draft.submit_for_review(
        at=_NOW - timedelta(days=2),
        actor_reference="test-owner",
        reason="Submit the profile for approval.",
    )
    return submitted.approve(
        at=_NOW - timedelta(days=1),
        actor_reference="test-owner",
        reason="Approve the profile for a use-case test.",
    )


def _authorization(
    source_id, *, grants: tuple[tuple[str, str], ...]
) -> SourceAuthorizationRevision:
    uses = frozenset(
        {
            ApprovedUse(
                access_method=SourceAccessMethod.OFFICIAL_API,
                operation=SourceOperation.ANALYZE_CONTENT,
                content_type="application/json",
                purpose="opportunity_discovery",
            )
        }
    )
    field_grants = frozenset(
        AuthoritativeFieldGrant(
            category="scholarship",
            field_path=field_path,
            basis=FieldAuthorityBasis.OFFICIAL_ORGANIZER_OR_PROGRAM,
            basis_reference=f"https://organizer.example/policies/{field_path.split('.')[-1]}",
        )
        for field_path, _ in grants
    )
    authorization = SourceAuthorization(
        source_id=source_id,
        source_name="Official organizer source",
        governance_status=GovernanceStatus.APPROVED,
        approved_scope=ApprovedScope(uses),
        policy_reference="https://organizer.example/terms",
        policy_version="2026-01",
        reviewed_at=_NOW - timedelta(days=2),
        authoritative_fields=field_grants,
    )
    return SourceAuthorizationRevision(
        authorization=authorization,
        version=7,
        recorded_at=_NOW - timedelta(days=2),
        decided_by="test-owner",
        change_reason="Approve this source for controlled extraction.",
    )


def _command(source_item: SourceItem) -> EvaluateSourceItemValidationCommand:
    return EvaluateSourceItemValidationCommand(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        candidate_category="scholarship",
        context_key="general",
        analyzer_version=_BATCH[0],
        prompt_version=_BATCH[1],
        schema_version=_BATCH[2],
    )


class MemoryUnitOfWork:
    """Transaction-oriented test double for the unified catalog boundary."""

    def __init__(
        self,
        *,
        source_item: SourceItem | None,
        source_fields: tuple[SourceFieldAssessment, ...],
        profile: OpportunityValidationProfileRevision | None,
        authorization_revision: SourceAuthorizationRevision | None,
        created: bool = True,
    ) -> None:
        self.source_items = _AsyncRepo(get_current=source_item)
        self.source_assertions = _AsyncRepo(source_fields=source_fields)
        self.source_authorizations = _AsyncRepo(current=authorization_revision)
        self.opportunity_validation_profiles = _AsyncRepo(approved=profile)
        self.source_item_validation_assessments = _AsyncRepo(created=created)
        self.commit_count = 0
        self.rollback_count = 0
        self._snapshot = None

    async def __aenter__(self) -> Self:
        self._snapshot = deepcopy(self.source_item_validation_assessments.calls)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if exc_type is not None:
            self.rollback_count += 1
        self._snapshot = None

    async def commit(self) -> None:
        self.commit_count += 1


class _AsyncRepo:
    """Configurable async repository double with inspectable awaited arguments."""

    def __init__(
        self,
        *,
        get_current=None,
        source_fields=(),
        approved=None,
        current=None,
        created: bool = True,
    ) -> None:
        self._current = get_current
        self._source_fields = source_fields
        self._approved = approved
        self._authorization = current
        self._created = created
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def get_current(self, *args, **kwargs):
        self.calls.append(("get_current", {"args": args, **kwargs}))
        return self._current if self._current is not None else self._authorization

    async def list_source_field_assessments(self, **kwargs):
        self.calls.append(("list_source_field_assessments", kwargs))
        return self._source_fields

    async def get_approved(self, **kwargs):
        self.calls.append(("get_approved", kwargs))
        return self._approved

    async def add_or_get(self, assessment):
        self.calls.append(("add_or_get", {"assessment": assessment}))
        return assessment, self._created


@pytest.fixture
def source_item() -> SourceItem:
    return _source_item()


@pytest.fixture
def source_fields(source_item: SourceItem) -> tuple[SourceFieldAssessment, ...]:
    return (
        _source_field(source_item, "opportunity.title", value="Research fellowship"),
        _source_field(source_item, "application.deadline", value="2027-03-31"),
    )


@pytest.mark.asyncio
async def test_authoritative_required_fields_are_accepted_and_persisted_atomically(
    source_item: SourceItem,
    source_fields: tuple[SourceFieldAssessment, ...],
) -> None:
    profile = _profile()
    authorization = _authorization(
        source_item.identity.source_id,
        grants=(
            ("opportunity.title", "title"),
            ("application.deadline", "deadline"),
        ),
    )
    unit_of_work = MemoryUnitOfWork(
        source_item=source_item,
        source_fields=source_fields,
        profile=profile,
        authorization_revision=authorization,
    )

    result = await EvaluateSourceItemValidation(unit_of_work, clock=lambda: _NOW).execute(
        _command(source_item)
    )

    assert result.created is True
    assert result.assessment.status is SourceItemValidationStatus.ACCEPTED_FOR_DEDUPLICATION
    assert result.assessment.source_item_id == source_item.source_item_id
    assert result.assessment.source_item_version == source_item.version
    assert result.assessment.source_id == source_item.identity.source_id
    assert unit_of_work.source_items.calls[0][1]["for_update"] is True
    assert result.assessment.validation_profile_id == profile.profile_id
    assert result.assessment.validation_profile_revision == profile.revision
    assert result.assessment.source_authorization_version == authorization.version
    assert unit_of_work.source_authorizations.calls[0][1]["for_update"] is True
    assert unit_of_work.opportunity_validation_profiles.calls[0][1]["for_update"] is True
    assert unit_of_work.source_item_validation_assessments.calls[0][0] == "add_or_get"
    assert unit_of_work.commit_count == 1
    assert unit_of_work.rollback_count == 0


@pytest.mark.asyncio
async def test_no_approved_profile_is_persisted_as_durable_non_accepted_decision(
    source_item: SourceItem,
    source_fields: tuple[SourceFieldAssessment, ...],
) -> None:
    unit_of_work = MemoryUnitOfWork(
        source_item=source_item,
        source_fields=source_fields,
        profile=None,
        authorization_revision=None,
    )

    result = await EvaluateSourceItemValidation(unit_of_work, clock=lambda: _NOW).execute(
        _command(source_item)
    )

    assert result.assessment.status is SourceItemValidationStatus.NO_APPROVED_PROFILE
    assert result.assessment.reasons == ("no_approved_profile",)
    assert result.assessment.fields == ()
    assert result.assessment.validation_profile_id is None
    assert result.assessment.source_authorization_version is None
    assert unit_of_work.source_item_validation_assessments.calls[0][0] == "add_or_get"
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_authority_for_one_field_is_not_borrowed_by_another_required_field(
    source_item: SourceItem,
    source_fields: tuple[SourceFieldAssessment, ...],
) -> None:
    profile = _profile()
    authorization = _authorization(
        source_item.identity.source_id,
        grants=(("opportunity.title", "title"),),
    )
    unit_of_work = MemoryUnitOfWork(
        source_item=source_item,
        source_fields=source_fields,
        profile=profile,
        authorization_revision=authorization,
    )

    result = await EvaluateSourceItemValidation(unit_of_work, clock=lambda: _NOW).execute(
        _command(source_item)
    )

    assert result.assessment.status is SourceItemValidationStatus.INSUFFICIENT_EVIDENCE
    deadline = next(
        field for field in result.assessment.fields if field.field_path == "application.deadline"
    )
    assert deadline.has_authoritative_explicit_evidence is False
    assert "required_field_not_authoritative:application.deadline" in result.assessment.reasons


@pytest.mark.asyncio
async def test_missing_source_authorization_means_no_authoritative_evidence(
    source_item: SourceItem,
    source_fields: tuple[SourceFieldAssessment, ...],
) -> None:
    unit_of_work = MemoryUnitOfWork(
        source_item=source_item,
        source_fields=source_fields,
        profile=_profile(),
        authorization_revision=None,
    )

    result = await EvaluateSourceItemValidation(unit_of_work, clock=lambda: _NOW).execute(
        _command(source_item)
    )

    assert result.assessment.status is SourceItemValidationStatus.NEEDS_REVIEW
    assert result.assessment.source_authorization_version is None
    assert "critical_field_not_authoritative:opportunity.title" in result.assessment.reasons


@pytest.mark.asyncio
async def test_stale_source_item_version_is_rejected_before_reading_assertions(
    source_item: SourceItem,
) -> None:
    unit_of_work = MemoryUnitOfWork(
        source_item=source_item,
        source_fields=(),
        profile=None,
        authorization_revision=None,
    )
    stale_command = EvaluateSourceItemValidationCommand(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version + 1,
        candidate_category="scholarship",
        context_key="general",
        analyzer_version=_BATCH[0],
        prompt_version=_BATCH[1],
        schema_version=_BATCH[2],
    )

    with pytest.raises(InvariantViolation, match="no longer current"):
        await EvaluateSourceItemValidation(unit_of_work, clock=lambda: _NOW).execute(stale_command)

    assert unit_of_work.source_assertions.calls == []
    assert unit_of_work.source_item_validation_assessments.calls == []
    assert unit_of_work.commit_count == 0
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_missing_source_item_is_reported_without_creating_an_assessment(
    source_item: SourceItem,
) -> None:
    unit_of_work = MemoryUnitOfWork(
        source_item=None,
        source_fields=(),
        profile=None,
        authorization_revision=None,
    )

    with pytest.raises(ApplicationResourceNotFound):
        await EvaluateSourceItemValidation(unit_of_work, clock=lambda: _NOW).execute(
            _command(source_item)
        )

    assert unit_of_work.source_assertions.calls == []
    assert unit_of_work.source_item_validation_assessments.calls == []
    assert unit_of_work.commit_count == 0


@pytest.mark.asyncio
async def test_absent_extraction_batch_is_retryable_error_not_synthetic_validation(
    source_item: SourceItem,
) -> None:
    unit_of_work = MemoryUnitOfWork(
        source_item=source_item,
        source_fields=(),
        profile=_profile(),
        authorization_revision=None,
    )

    with pytest.raises(InvariantViolation, match="extraction batch must be persisted"):
        await EvaluateSourceItemValidation(unit_of_work, clock=lambda: _NOW).execute(
            _command(source_item)
        )

    assert unit_of_work.source_item_validation_assessments.calls == []
    assert unit_of_work.commit_count == 0


@pytest.mark.asyncio
async def test_existing_idempotent_result_is_returned_without_creating_a_second_assessment(
    source_item: SourceItem,
    source_fields: tuple[SourceFieldAssessment, ...],
) -> None:
    unit_of_work = MemoryUnitOfWork(
        source_item=source_item,
        source_fields=source_fields,
        profile=None,
        authorization_revision=None,
        created=False,
    )

    result = await EvaluateSourceItemValidation(unit_of_work, clock=lambda: _NOW).execute(
        _command(source_item)
    )

    assert result.created is False
    assert result.assessment.status is SourceItemValidationStatus.NO_APPROVED_PROFILE
    assert unit_of_work.source_item_validation_assessments.calls[0][0] == "add_or_get"
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_naive_clock_is_rejected_before_opening_transaction(
    source_item: SourceItem,
    source_fields: tuple[SourceFieldAssessment, ...],
) -> None:
    unit_of_work = MemoryUnitOfWork(
        source_item=source_item,
        source_fields=source_fields,
        profile=None,
        authorization_revision=None,
    )

    with pytest.raises(ValueError, match="aware timestamp"):
        await EvaluateSourceItemValidation(
            unit_of_work,
            clock=lambda: datetime(2026, 12, 27, 12, 0),
        ).execute(_command(source_item))

    assert unit_of_work.commit_count == 0
