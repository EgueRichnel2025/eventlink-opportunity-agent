"""HTTP tests for the owner-only read endpoint for waiting match-resolution cases."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Self

import httpx
import pytest
from fastapi import FastAPI

from opportunity_agent.api.v1.admin import match_resolution_cases_router
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import InvalidAccessToken
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.source_item_matching import (
    GetMatchResolutionCaseDetail,
    ListOpenMatchResolutionCases,
    ListWaitingMatchResolutionCases,
)
from opportunity_agent.domain.assertions import (
    AssertionStatus,
    Evidence,
    EvidenceLocator,
    EvidenceLocatorKind,
    ExtractedAssertion,
    FieldAssertionAssessment,
    SourceFieldAssessment,
)
from opportunity_agent.domain.matching import (
    CandidateRetrievalMethod,
    MatchBasis,
    MatchCandidate,
    MatchCriterion,
    MatchOutcome,
    MatchResolutionAcquisitionAttempt,
    MatchResolutionCaseEventType,
    MatchResolutionCaseStatus,
    OpportunityMatchEvaluation,
    OpportunityMatchEvaluationStatus,
    OpportunityMatchResolutionCase,
    OpportunityMatchResolutionCaseRevision,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance

OWNER_ISSUER = "https://identity.example.test"
OWNER_SUBJECT = "project-owner"
NOW = datetime(2026, 12, 25, 21, 0, tzinfo=UTC)


def make_actor(subject: str = OWNER_SUBJECT) -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject=subject,
        authenticated_at=datetime.now(UTC),
        authentication_method="test-verifier",
    )


class StubAccessTokenVerifier:
    async def verify(self, token: str) -> AuthenticatedActor:
        if token == "owner-token":
            return make_actor()
        if token == "non-owner-token":
            return make_actor("ordinary-user")
        raise InvalidAccessToken()


class MemoryResolutionCaseRepository:
    def __init__(self, cases: tuple[OpportunityMatchResolutionCase, ...]) -> None:
        self.cases = cases
        self.open_list_calls: list[tuple[int, int]] = []
        self.open_count_calls = 0
        self.revisions = {case.case_id: (make_revision(case),) for case in cases}

    async def get_by_id(self, case_id: EntityId):
        return next((case for case in self.cases if case.case_id == case_id), None)

    async def list_revisions(self, case_id: EntityId, *, limit: int, offset: int = 0):
        return self.revisions.get(case_id, ())[offset : offset + limit]

    async def count_revisions(self, case_id: EntityId) -> int:
        return len(self.revisions.get(case_id, ()))

    async def list_waiting_for_evidence(self, *, limit: int, offset: int = 0):
        waiting = tuple(
            case
            for case in self.cases
            if case.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
        )
        return waiting[offset : offset + limit]

    async def count_waiting_for_evidence(self) -> int:
        return sum(
            case.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE for case in self.cases
        )

    async def list_open_for_review(self, *, limit: int, offset: int = 0):
        self.open_list_calls.append((limit, offset))
        return self.cases[offset : offset + limit]

    async def count_open_for_review(self) -> int:
        self.open_count_calls += 1
        return len(self.cases)


class MemoryEvaluationRepository:
    def __init__(self, evaluations):
        self.evaluations = {item.evaluation_id: item for item in evaluations}

    async def get_many_by_ids(self, evaluation_ids):
        return tuple(self.evaluations[identifier] for identifier in evaluation_ids)


class MemorySourceAssertionRepository:
    def __init__(self, assertions: tuple[ExtractedAssertion, ...]) -> None:
        self.assertions = {item.assertion_id: item for item in assertions}
        self.field_assessments = []
        for assertion in assertions:
            common = {
                "source_item_id": assertion.source_item_id,
                "source_item_version": assertion.source_item_version,
                "analyzer_version": assertion.analyzer_version,
                "prompt_version": assertion.prompt_version,
                "schema_version": assertion.schema_version,
                "assessed_at": assertion.extracted_at,
            }
            self.field_assessments.extend(
                (
                    SourceFieldAssessment(
                        **common,
                        assessment=FieldAssertionAssessment(
                            field_path=assertion.field_path,
                            status=assertion.status,
                            assertions=(assertion,),
                        ),
                    ),
                    SourceFieldAssessment(
                        **common,
                        assessment=FieldAssertionAssessment(
                            field_path="opportunity.deadline",
                            status=AssertionStatus.MISSING,
                            reason="The source page does not publish a deadline.",
                        ),
                    ),
                )
            )

    async def list_assertions_by_ids(self, assertion_ids):
        return tuple(self.assertions[identifier] for identifier in assertion_ids)

    async def list_field_assessments_by_assertion_ids(self, assertion_ids):
        batch_keys = {
            (
                assertion.source_item_id,
                assertion.source_item_version,
                assertion.analyzer_version,
                assertion.prompt_version,
                assertion.schema_version,
            )
            for assertion in (self.assertions[identifier] for identifier in assertion_ids)
        }
        return tuple(
            item
            for item in self.field_assessments
            if (
                item.source_item_id,
                item.source_item_version,
                item.analyzer_version,
                item.prompt_version,
                item.schema_version,
            )
            in batch_keys
        )


class MemorySourceItemRepository:
    def __init__(self, items: tuple[SourceItem, ...]) -> None:
        self.items = {(item.source_item_id, item.version): item for item in items}

    async def get_versions(self, references):
        return tuple(self.items[reference] for reference in dict.fromkeys(references))


class MemoryAcquisitionAttemptRepository:
    def __init__(self, attempts: tuple[MatchResolutionAcquisitionAttempt, ...]) -> None:
        self.attempts = attempts
        self.list_calls: list[tuple[EntityId, int, int]] = []
        self.count_calls: list[EntityId] = []

    async def list_for_case(
        self,
        case_id: EntityId,
        *,
        limit: int = 100,
        offset: int = 0,
    ):
        self.list_calls.append((case_id, limit, offset))
        matching = tuple(attempt for attempt in self.attempts if attempt.case_id == case_id)
        return matching[offset : offset + limit]

    async def count_for_case(self, case_id: EntityId) -> int:
        self.count_calls.append(case_id)
        return sum(attempt.case_id == case_id for attempt in self.attempts)


class MemoryUnitOfWork:
    def __init__(self, cases: tuple[OpportunityMatchResolutionCase, ...]) -> None:
        self.match_resolution_cases = MemoryResolutionCaseRepository(cases)
        self.match_evaluations = MemoryEvaluationRepository(
            tuple(case.current_evaluation for case in cases)
        )
        trace_pairs = tuple(make_assertion_and_source_item(case) for case in cases)
        self.source_assertions = MemorySourceAssertionRepository(
            tuple(assertion for assertion, _ in trace_pairs)
        )
        self.source_items = MemorySourceItemRepository(
            tuple(source_item for _, source_item in trace_pairs)
        )
        attempts = tuple(
            MatchResolutionAcquisitionAttempt.start(
                case_id=case.case_id,
                case_revision=case.revision,
                source_id=new_entity_id(),
                connector_id="synthetic-evidence-search",
                attempt_number=1,
                keyword_fingerprint="b" * 64,
                at=NOW.replace(second=2),
            )
            for case in cases
        )
        self.match_resolution_acquisition_attempts = MemoryAcquisitionAttemptRepository(attempts)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


def make_case() -> OpportunityMatchResolutionCase:
    candidate = MatchCandidate(
        source_item_id=new_entity_id(),
        source_item_version=2,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(4),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="candidate-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.82"),
    )
    evaluation = OpportunityMatchEvaluation.create(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=(
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=(new_entity_id(),),
                explanation="An official identity field is contradictory.",
            ),
        ),
        rationale="Conflicting identity values remain unresolved.",
        compared_source_item_count=2,
        evaluated_at=NOW,
    )
    return OpportunityMatchResolutionCase.open(evaluation, at=NOW)


def make_assertion_and_source_item(
    case: OpportunityMatchResolutionCase,
) -> tuple[ExtractedAssertion, SourceItem]:
    candidate = case.current_evaluation.candidate
    source_id = new_entity_id()
    url = "https://opportunities.example.test/api-route/42"
    source_item = SourceItem(
        source_item_id=candidate.source_item_id,
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="api-route-42",
            canonical_url=url,
        ),
        provenance=SourceProvenance(
            source_id=source_id,
            connector_id="official-feed",
            original_url=url,
            retrieved_at=NOW,
        ),
        content_fingerprint="c" * 64,
        retrieved_at=NOW,
        version=candidate.source_item_version,
        title="Original API-route publication",
        author_label="Official agency",
        content_type="text/html",
    )
    evidence = Evidence.capture(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        locator=EvidenceLocator(
            kind=EvidenceLocatorKind.TEXT_QUOTE,
            locator="/event/id",
            quote="Official event identifier: EVT-99",
        ),
        observed_value="EVT-99",
        at=NOW,
    )
    assertion = ExtractedAssertion(
        assertion_id=case.current_evaluation.basis[0].assertion_ids[0],
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        field_path="event.identifier",
        value="EVT-99",
        status=AssertionStatus.EXPLICIT,
        evidence=(evidence,),
        confidence=Decimal("0.93"),
        analyzer_version="api-extractor-v1",
        prompt_version="api-prompt-v2",
        schema_version="api-assertions-v1",
        extracted_at=NOW,
    )
    return assertion, source_item


def make_ready_case() -> OpportunityMatchResolutionCase:
    waiting = make_case()
    return waiting.wake_for_relevant_evidence(
        evidence_changed_at=NOW.replace(second=1),
        at=NOW.replace(second=2),
    )


def make_revision(
    case: OpportunityMatchResolutionCase,
    *,
    revision: int | None = None,
    event_type: MatchResolutionCaseEventType | None = None,
) -> OpportunityMatchResolutionCaseRevision:
    return OpportunityMatchResolutionCaseRevision(
        revision_id=new_entity_id(),
        case_id=case.case_id,
        revision=revision if revision is not None else case.revision,
        event_type=(
            event_type
            if event_type is not None
            else (
                MatchResolutionCaseEventType.OPENED
                if case.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
                else MatchResolutionCaseEventType.EVIDENCE_CHANGED
            )
        ),
        evaluation_id=case.current_evaluation.evaluation_id,
        status=case.status,
        trigger_reason=case.trigger_reason,
        resume_condition=case.resume_condition,
        closure_rationale=None,
        occurred_at=case.opened_at,
    )


def create_app(*, configure_service: bool = True) -> FastAPI:
    app = FastAPI()
    app.include_router(match_resolution_cases_router)
    app.state.access_token_verifier = StubAccessTokenVerifier()
    if configure_service:
        authorizer = ProjectOwnerSourceGovernanceAuthorizer(OWNER_ISSUER, OWNER_SUBJECT)
        app.state.match_resolution_case_list_service = ListWaitingMatchResolutionCases(
            MemoryUnitOfWork((make_case(), make_case())),
            authorizer,
        )
        app.state.match_resolution_case_open_list_service = ListOpenMatchResolutionCases(
            MemoryUnitOfWork((make_case(), make_ready_case())),
            authorizer,
        )
        detail_case = make_case()
        detail_unit_of_work = MemoryUnitOfWork((detail_case,))
        app.state.match_resolution_case_detail_service = GetMatchResolutionCaseDetail(
            detail_unit_of_work,
            authorizer,
        )
        app.state.detail_unit_of_work = detail_unit_of_work
        app.state.detail_case_id = detail_case.case_id
    return app


async def request(
    app: FastAPI,
    *,
    token: str = "owner-token",
    path: str = "/api/v1/admin/match-resolution-cases/waiting?limit=1",
) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        return await client.get(path, headers={"Authorization": f"Bearer {token}"})


@pytest.mark.asyncio
async def test_owner_can_read_a_paginated_waiting_case_with_evidence_references() -> None:
    response = await request(create_app())

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_count"] == 2
    assert payload["limit"] == 1
    assert payload["offset"] == 0
    assert len(payload["items"]) == 1
    case = payload["items"][0]
    assert case["status"] == "waiting_for_evidence"
    assert case["evaluation_status"] == "internal_conflict"
    assert len(case["basis"]) == 1
    assert len(case["basis"][0]["assertion_ids"]) == 1


@pytest.mark.asyncio
async def test_non_owner_cannot_read_waiting_cases() -> None:
    response = await request(create_app(), token="non-owner-token")

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_missing_service_fails_closed() -> None:
    response = await request(create_app(configure_service=False))

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_invalid_page_size_is_rejected_by_http_contract() -> None:
    response = await request(
        create_app(),
        path="/api/v1/admin/match-resolution-cases/waiting?limit=101",
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_owner_can_read_both_waiting_and_ready_open_cases() -> None:
    response = await request(
        create_app(),
        path="/api/v1/admin/match-resolution-cases/open?limit=2&offset=0",
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_count"] == 2
    assert payload["limit"] == 2
    assert payload["offset"] == 0
    assert [item["status"] for item in payload["items"]] == [
        "waiting_for_evidence",
        "ready_for_reevaluation",
    ]
    assert all(item["evaluation_status"] == "internal_conflict" for item in payload["items"])
    assert all(len(item["basis"]) == 1 for item in payload["items"])
    assert payload["items"][0]["resume_condition"] == "relevant_evidence_changed"
    assert payload["items"][1]["resume_condition"] is None


@pytest.mark.asyncio
async def test_non_owner_cannot_read_open_cases() -> None:
    response = await request(
        create_app(),
        token="non-owner-token",
        path="/api/v1/admin/match-resolution-cases/open",
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_missing_open_case_service_fails_closed() -> None:
    response = await request(
        create_app(configure_service=False),
        path="/api/v1/admin/match-resolution-cases/open",
    )

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_invalid_open_case_page_size_is_rejected_by_http_contract() -> None:
    response = await request(
        create_app(),
        path="/api/v1/admin/match-resolution-cases/open?limit=101",
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_owner_can_read_case_detail_with_lifecycle_history_and_attempts() -> None:
    app = create_app()
    case_id = app.state.detail_case_id
    response = await request(
        app,
        path=f"/api/v1/admin/match-resolution-cases/{case_id}?history_limit=10",
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["case"]["case_id"] == str(case_id)
    assert payload["case"]["status"] == "waiting_for_evidence"
    assert payload["history_total_count"] == 1
    assert payload["history_limit"] == 10
    assert payload["history_offset"] == 0
    assert len(payload["history"]) == 1
    assert payload["history"][0]["event_type"] == "opened"
    assert payload["history"][0]["status"] == "waiting_for_evidence"
    assert (
        payload["history"][0]["evaluation"]["evaluation_id"]
        == payload["history"][0]["evaluation_id"]
    )
    assert payload["history"][0]["evaluation"]["rationale"] == payload["case"]["rationale"]
    assert payload["history"][0]["evaluation"]["basis"] == payload["case"]["basis"]
    assert payload["current_assertions"][0]["value"] == "EVT-99"
    assert payload["current_assertions"][0]["confidence"] == "0.93"
    assert [item["status"] for item in payload["current_field_assessments"]] == [
        "explicit",
        "missing",
    ]
    assert payload["current_field_assessments"][1]["reason"] == (
        "The source page does not publish a deadline."
    )
    assert payload["current_field_assessments"][0]["assertions"][0]["value"] == "EVT-99"
    assert payload["current_field_assessments"][0]["assertions"][0]["evidence"][0]["quote"] == (
        "Official event identifier: EVT-99"
    )
    assert (
        payload["history"][0]["evaluation"]["field_assessments"]
        == (payload["current_field_assessments"])
    )
    assert (
        payload["current_assertions"][0]["source"]["original_url"]
        == "https://opportunities.example.test/api-route/42"
    )
    assert (
        payload["current_assertions"][0]["evidence"][0]["quote"]
        == "Official event identifier: EVT-99"
    )
    assert payload["history"][0]["evaluation"]["assertions"][0]["field_path"] == "event.identifier"
    assert (
        payload["history"][0]["evaluation"]["field_assessments"][0]["assertions"][0]["value"]
        == "EVT-99"
    )
    assert len(payload["acquisition_attempts"]) == 1
    assert payload["acquisition_attempt_total_count"] == 1
    assert payload["attempt_limit"] == 100
    assert payload["attempt_offset"] == 0
    assert payload["acquisition_attempts"][0]["connector_id"] == "synthetic-evidence-search"
    assert "keyword_fingerprint" not in payload["acquisition_attempts"][0]


@pytest.mark.asyncio
async def test_unknown_case_id_returns_not_found() -> None:
    response = await request(
        create_app(),
        path=f"/api/v1/admin/match-resolution-cases/{new_entity_id()}",
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_non_owner_cannot_read_case_detail() -> None:
    app = create_app()
    response = await request(
        app,
        token="non-owner-token",
        path=f"/api/v1/admin/match-resolution-cases/{app.state.detail_case_id}",
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_missing_case_detail_service_fails_closed() -> None:
    response = await request(
        create_app(configure_service=False),
        path=f"/api/v1/admin/match-resolution-cases/{new_entity_id()}",
    )

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_invalid_case_history_page_is_rejected_by_http_contract() -> None:
    app = create_app()
    response = await request(
        app,
        path=f"/api/v1/admin/match-resolution-cases/{app.state.detail_case_id}?history_limit=101",
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_invalid_case_uuid_is_rejected_by_http_contract() -> None:
    response = await request(
        create_app(),
        path="/api/v1/admin/match-resolution-cases/not-a-uuid",
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_detail_history_page_can_be_empty_while_total_remains_available() -> None:
    app = create_app()
    response = await request(
        app,
        path=f"/api/v1/admin/match-resolution-cases/{app.state.detail_case_id}?history_limit=10&history_offset=1",
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["history"] == []
    assert payload["history_total_count"] == 1
    assert payload["history_offset"] == 1


@pytest.mark.asyncio
async def test_detail_route_paginates_acquisition_attempts_independently() -> None:
    app = create_app()
    response = await request(
        app,
        path=(
            f"/api/v1/admin/match-resolution-cases/{app.state.detail_case_id}"
            "?history_limit=10&attempt_limit=1&attempt_offset=1"
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["acquisition_attempts"] == []
    assert payload["acquisition_attempt_total_count"] == 1
    assert payload["attempt_limit"] == 1
    assert payload["attempt_offset"] == 1


@pytest.mark.asyncio
async def test_invalid_acquisition_attempt_page_is_rejected_by_http_contract() -> None:
    app = create_app()
    response = await request(
        app,
        path=(f"/api/v1/admin/match-resolution-cases/{app.state.detail_case_id}?attempt_limit=101"),
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_case_detail_returns_distinct_historical_evaluations_for_each_revision() -> None:
    app = create_app()
    unit_of_work = app.state.detail_unit_of_work
    original_case = unit_of_work.match_resolution_cases.cases[0]
    first_evaluation = original_case.current_evaluation
    second_evaluation = replace(
        first_evaluation,
        evaluation_id=new_entity_id(),
        evaluated_at=NOW + timedelta(seconds=5),
        rationale="The second evaluation preserves a later explanation.",
    )
    current_case = original_case.refresh(
        second_evaluation,
        at=NOW + timedelta(seconds=6),
    )
    unit_of_work.match_resolution_cases.cases = (current_case,)
    unit_of_work.match_resolution_cases.revisions = {
        current_case.case_id: (
            make_revision(
                original_case, revision=1, event_type=MatchResolutionCaseEventType.OPENED
            ),
            make_revision(
                current_case,
                revision=2,
                event_type=MatchResolutionCaseEventType.EVIDENCE_REFRESHED,
            ),
        )
    }
    unit_of_work.match_evaluations = MemoryEvaluationRepository(
        (first_evaluation, second_evaluation)
    )

    response = await request(
        app,
        path=f"/api/v1/admin/match-resolution-cases/{current_case.case_id}",
    )

    assert response.status_code == 200
    payload = response.json()
    history = payload["history"]
    assert [item["revision"] for item in history] == [1, 2]
    assert [item["event_type"] for item in history] == ["opened", "evidence_refreshed"]
    assert history[0]["evaluation_id"] == str(first_evaluation.evaluation_id)
    assert history[1]["evaluation_id"] == str(second_evaluation.evaluation_id)
    assert history[0]["evaluation"]["rationale"] == first_evaluation.rationale
    assert history[1]["evaluation"]["rationale"] == second_evaluation.rationale
    assert history[0]["evaluation"]["evaluated_at"] != history[1]["evaluation"]["evaluated_at"]
    assert history[0]["evaluation"]["evaluation_id"] != history[1]["evaluation"]["evaluation_id"]
