"""Tests for versioned persistence of reviewed source authorization decisions."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.authoritative_field_grant import (
    AuthoritativeFieldGrant,
    FieldAuthorityBasis,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)
from opportunity_agent.persistence.errors import (
    PersistenceConcurrencyConflict,
    PersistenceMappingError,
    PersistenceResourceNotFound,
    SourceAuthorizationConflict,
)
from opportunity_agent.persistence.models.source_governance import (
    SourceAuthorizationModel,
    SourceAuthorizationVersionModel,
)
from opportunity_agent.persistence.repositories.source_authorizations import (
    SqlAlchemySourceAuthorizationRepository,
    _approved_hosts_from_json,
    _approved_hosts_to_json,
    _authoritative_fields_from_json,
    _authoritative_fields_to_json,
    _scope_from_json,
    _scope_to_json,
    source_authorization_revision_from_models,
)

NOW = datetime(2026, 12, 14, 16, 0, tzinfo=UTC)


def make_authorization(
    *,
    source_id: EntityId | None = None,
    status: GovernanceStatus = GovernanceStatus.APPROVED,
    approved_hosts: frozenset[str] = frozenset(),
    authoritative_fields: frozenset[AuthoritativeFieldGrant] = frozenset(),
) -> SourceAuthorization:
    identifier = source_id or new_entity_id()
    if status is GovernanceStatus.APPROVED:
        return SourceAuthorization(
            source_id=identifier,
            source_name="Official scholarship source",
            governance_status=status,
            approved_scope=ApprovedScope(
                uses=frozenset(
                    {
                        ApprovedUse(
                            access_method=SourceAccessMethod.PUBLIC_FEED,
                            operation=SourceOperation.DISCOVER,
                            content_type="application/rss+xml",
                            purpose="opportunity_discovery",
                        ),
                        ApprovedUse(
                            access_method=SourceAccessMethod.PUBLIC_FEED,
                            operation=SourceOperation.STORE_CONTENT,
                            content_type="text/html",
                            purpose="opportunity_discovery",
                        ),
                    }
                )
            ),
            policy_reference="https://source.example/terms",
            policy_version="2026-12",
            reviewed_at=NOW - timedelta(days=1),
            review_due_at=NOW + timedelta(days=90),
            approved_hosts=approved_hosts,
            authoritative_fields=authoritative_fields,
        )
    return SourceAuthorization(
        source_id=identifier,
        source_name="Official scholarship source",
        governance_status=status,
    )


def make_revision(
    *,
    version: int = 1,
    status: GovernanceStatus = GovernanceStatus.APPROVED,
    source_id: EntityId | None = None,
    approved_hosts: frozenset[str] = frozenset(),
    authoritative_fields: frozenset[AuthoritativeFieldGrant] = frozenset(),
) -> SourceAuthorizationRevision:
    return SourceAuthorizationRevision(
        authorization=make_authorization(
            source_id=source_id,
            status=status,
            approved_hosts=approved_hosts,
            authoritative_fields=authoritative_fields,
        ),
        version=version,
        recorded_at=NOW + timedelta(days=version - 1),
        decided_by="governance-reviewer",
        change_reason=f"Governance decision revision {version}.",
    )


def models_for(revision: SourceAuthorizationRevision):
    authorization = revision.authorization
    aggregate = SourceAuthorizationModel(
        source_id=authorization.source_id,
        current_version=revision.version,
        current_status=authorization.governance_status.value,
        created_at=NOW,
    )
    version = SourceAuthorizationVersionModel(
        source_id=authorization.source_id,
        version=revision.version,
        governance_status=authorization.governance_status.value,
        source_name=authorization.source_name,
        approved_scope=_scope_to_json(authorization.approved_scope),
        approved_hosts=_approved_hosts_to_json(authorization.approved_hosts),
        authoritative_fields=_authoritative_fields_to_json(authorization.authoritative_fields),
        policy_reference=authorization.policy_reference,
        policy_version=authorization.policy_version,
        reviewed_at=authorization.reviewed_at,
        review_due_at=authorization.review_due_at,
        recorded_at=revision.recorded_at,
        decided_by=revision.decided_by,
        change_reason=revision.change_reason,
    )
    return aggregate, version


def make_authority_grant(
    *,
    category: str = "fellowship",
    field_path: str = "opportunity.title",
) -> AuthoritativeFieldGrant:
    return AuthoritativeFieldGrant(
        category=category,
        field_path=field_path,
        basis=FieldAuthorityBasis.RESPONSIBLE_INSTITUTION,
        basis_reference="https://source.example.org/official-program",
    )


def test_authoritative_field_grants_round_trip_in_stable_order() -> None:
    grants = frozenset(
        {
            make_authority_grant(field_path="funding.award_ceiling"),
            make_authority_grant(),
        }
    )

    payload = _authoritative_fields_to_json(grants)

    assert payload == sorted(payload, key=lambda row: (row["category"], row["field_path"]))
    assert _authoritative_fields_from_json(payload) == grants


@pytest.mark.parametrize(
    "payload",
    [
        None,
        "not-an-array",
        [{}],
        [{"category": "fellowship", "field_path": "opportunity.title"}],
        [
            {
                "category": "fellowship",
                "field_path": "opportunity.title",
                "basis": "UNKNOWN",
                "basis_reference": "https://source.example.org/official-program",
            }
        ],
        [
            {
                "category": "fellowship",
                "field_path": "opportunity.title",
                "basis": "RESPONSIBLE_INSTITUTION",
                "basis_reference": "http://source.example.org/official-program",
            }
        ],
    ],
)
def test_invalid_authoritative_field_json_is_rejected(payload: object) -> None:
    with pytest.raises(PersistenceMappingError):
        _authoritative_fields_from_json(payload)


def test_duplicate_authoritative_field_declarations_are_rejected() -> None:
    grant = make_authority_grant()
    payload = _authoritative_fields_to_json(frozenset({grant})) * 2

    with pytest.raises(PersistenceMappingError, match="duplicates"):
        _authoritative_fields_from_json(payload)


def test_authorized_scope_json_round_trips_exact_permission_tuples() -> None:
    authorization = make_authorization()

    payload = _scope_to_json(authorization.approved_scope)
    restored = _scope_from_json(payload)

    assert restored == authorization.approved_scope
    assert payload is not None
    assert len(payload) == 2
    assert payload == sorted(
        payload,
        key=lambda row: (
            row["access_method"],
            row["operation"],
            row["content_type"],
            row["purpose"],
        ),
    )


@pytest.mark.parametrize(
    "payload",
    [
        "not-an-array",
        [{"access_method": "PUBLIC_FEED"}],
        [
            {
                "access_method": "unknown",
                "operation": "DISCOVER",
                "content_type": "application/rss+xml",
                "purpose": "opportunity_discovery",
            }
        ],
        [
            {
                "access_method": "PUBLIC_FEED",
                "operation": "DISCOVER",
                "content_type": 17,
                "purpose": "opportunity_discovery",
            }
        ],
        [],
    ],
)
def test_invalid_persisted_approved_scope_is_rejected(payload: object) -> None:
    with pytest.raises(PersistenceMappingError):
        _scope_from_json(payload)


def test_scope_null_round_trips_for_unapproved_sources() -> None:
    assert _scope_to_json(None) is None
    assert _scope_from_json(None) is None


def test_authorization_revision_model_mapping_round_trips_review_evidence() -> None:
    revision = make_revision()
    aggregate, version = models_for(revision)

    restored = source_authorization_revision_from_models(aggregate, version)

    assert restored == revision


def test_authorization_revision_mapping_round_trips_field_authority_grants() -> None:
    grants = frozenset({make_authority_grant()})
    revision = make_revision(authoritative_fields=grants)
    aggregate, version = models_for(revision)

    restored = source_authorization_revision_from_models(aggregate, version)

    assert restored.authorization.authoritative_fields == grants
    assert version.authoritative_fields == _authoritative_fields_to_json(grants)


def test_authorization_revision_mapping_rejects_pointer_corruption() -> None:
    aggregate, version = models_for(make_revision())
    version.version = 2

    with pytest.raises(PersistenceMappingError, match="precedes its history"):
        source_authorization_revision_from_models(aggregate, version)


def test_authorization_revision_mapping_rejects_current_status_corruption() -> None:
    aggregate, version = models_for(make_revision())
    aggregate.current_status = GovernanceStatus.SUSPENDED.value

    with pytest.raises(PersistenceMappingError, match="current status"):
        source_authorization_revision_from_models(aggregate, version)


def test_authorization_table_ddl_contains_deferred_pointer_and_json_checks() -> None:
    dialect = postgresql.dialect()
    aggregate_ddl = str(CreateTable(SourceAuthorizationModel.__table__).compile(dialect=dialect))
    version_ddl = str(
        CreateTable(SourceAuthorizationVersionModel.__table__).compile(dialect=dialect)
    )

    assert "current_version" in aggregate_ddl
    assert "JSONB" in version_ddl
    assert "governance_status IN" in version_ddl
    assert "jsonb_typeof(approved_scope) = 'array'" in version_ddl
    pointer = next(
        constraint
        for constraint in SourceAuthorizationModel.__table__.constraints
        if constraint.name == "fk_source_authorizations_current_version"
    )
    assert pointer.deferrable is True
    assert pointer.initially == "DEFERRED"


@pytest.mark.asyncio
async def test_add_initial_persists_aggregate_before_version_snapshot() -> None:
    revision = make_revision()
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=None))),
        add=Mock(),
        flush=AsyncMock(),
    )

    await SqlAlchemySourceAuthorizationRepository(session).add_initial(revision)

    assert session.add.call_count == 2
    aggregate, version = [call.args[0] for call in session.add.call_args_list]
    assert isinstance(aggregate, SourceAuthorizationModel)
    assert isinstance(version, SourceAuthorizationVersionModel)
    assert aggregate.source_id == revision.authorization.source_id
    assert aggregate.current_version == 1
    assert version.approved_scope == _scope_to_json(revision.authorization.approved_scope)
    assert session.flush.await_count == 2


@pytest.mark.asyncio
async def test_add_initial_rejects_non_first_revision() -> None:
    revision = make_revision(version=2)
    session = SimpleNamespace(add=Mock(), flush=AsyncMock(), execute=AsyncMock())

    with pytest.raises(InvariantViolation, match="version one"):
        await SqlAlchemySourceAuthorizationRepository(session).add_initial(revision)

    session.execute.assert_not_awaited()
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_add_initial_rejects_duplicate_source_registry_entry() -> None:
    revision = make_revision()
    result = SimpleNamespace(scalar_one_or_none=Mock(return_value=revision.authorization.source_id))
    session = SimpleNamespace(execute=AsyncMock(return_value=result), add=Mock(), flush=AsyncMock())

    with pytest.raises(SourceAuthorizationConflict):
        await SqlAlchemySourceAuthorizationRepository(session).add_initial(revision)

    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_add_revision_updates_pointer_and_appends_immutable_snapshot() -> None:
    previous = make_revision()
    revision = make_revision(
        version=2,
        status=GovernanceStatus.SUSPENDED,
        source_id=previous.authorization.source_id,
    )
    aggregate, _ = models_for(previous)
    result = SimpleNamespace(scalar_one_or_none=Mock(return_value=aggregate))
    session = SimpleNamespace(execute=AsyncMock(return_value=result), add=Mock(), flush=AsyncMock())

    await SqlAlchemySourceAuthorizationRepository(session).add_revision(
        revision,
        expected_previous_version=1,
    )

    assert aggregate.current_version == 2
    assert aggregate.current_status == GovernanceStatus.SUSPENDED.value
    inserted = session.add.call_args.args[0]
    assert isinstance(inserted, SourceAuthorizationVersionModel)
    assert inserted.version == 2
    assert inserted.change_reason == revision.change_reason
    assert session.flush.await_count == 2


@pytest.mark.asyncio
async def test_add_revision_detects_stale_version() -> None:
    previous = make_revision()
    aggregate, _ = models_for(previous)
    result = SimpleNamespace(scalar_one_or_none=Mock(return_value=aggregate))
    session = SimpleNamespace(execute=AsyncMock(return_value=result), add=Mock(), flush=AsyncMock())

    with pytest.raises(PersistenceConcurrencyConflict):
        await SqlAlchemySourceAuthorizationRepository(session).add_revision(
            make_revision(version=2, source_id=previous.authorization.source_id),
            expected_previous_version=0,
        )

    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_add_revision_requires_existing_source() -> None:
    result = SimpleNamespace(scalar_one_or_none=Mock(return_value=None))
    session = SimpleNamespace(execute=AsyncMock(return_value=result), add=Mock(), flush=AsyncMock())
    revision = make_revision()

    with pytest.raises(PersistenceResourceNotFound):
        await SqlAlchemySourceAuthorizationRepository(session).add_revision(
            revision,
            expected_previous_version=0,
        )

    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_get_current_locks_aggregate_when_requested() -> None:
    revision = make_revision()
    aggregate, version = models_for(revision)
    result = SimpleNamespace(one_or_none=Mock(return_value=(aggregate, version)))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))

    restored = await SqlAlchemySourceAuthorizationRepository(session).get_current(
        revision.authorization.source_id,
        for_update=True,
    )

    assert restored == revision
    statement = session.execute.await_args.args[0]
    assert statement._for_update_arg is not None


@pytest.mark.asyncio
async def test_get_version_returns_exact_historical_authorization_snapshot() -> None:
    revision = make_revision()
    aggregate, version = models_for(revision)
    result = SimpleNamespace(one_or_none=Mock(return_value=(aggregate, version)))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))

    restored = await SqlAlchemySourceAuthorizationRepository(session).get_version(
        revision.authorization.source_id,
        revision.version,
    )

    assert restored == revision


def test_approved_hosts_json_round_trips_in_deterministic_order() -> None:
    payload = _approved_hosts_to_json(frozenset({"zeta.example", "provider.example"}))

    assert payload == ["provider.example", "zeta.example"]
    assert _approved_hosts_from_json(payload) == frozenset({"provider.example", "zeta.example"})
    assert _approved_hosts_from_json([]) == frozenset()


@pytest.mark.parametrize(
    "payload",
    [
        "not-an-array",
        [17],
        ["https://provider.example/apply"],
        ["127.0.0.1"],
        ["localhost"],
        ["provider.example", "PROVIDER.EXAMPLE."],
    ],
)
def test_invalid_persisted_approved_hosts_are_rejected(payload: object) -> None:
    with pytest.raises(PersistenceMappingError):
        _approved_hosts_from_json(payload)


def test_authorization_revision_mapping_preserves_approved_hosts() -> None:
    original = make_authorization()
    authorization = SourceAuthorization(
        source_id=original.source_id,
        source_name=original.source_name,
        governance_status=original.governance_status,
        approved_scope=original.approved_scope,
        approved_hosts=frozenset({"provider.example"}),
        policy_reference=original.policy_reference,
        policy_version=original.policy_version,
        reviewed_at=original.reviewed_at,
        review_due_at=original.review_due_at,
    )
    revision = SourceAuthorizationRevision(
        authorization=authorization,
        version=1,
        recorded_at=NOW,
        decided_by="governance-reviewer",
        change_reason="Reviewed official provider host.",
    )
    aggregate, version = models_for(revision)

    restored = source_authorization_revision_from_models(aggregate, version)

    assert restored.authorization.approved_hosts == frozenset({"provider.example"})


@pytest.mark.asyncio
async def test_find_current_approved_by_host_uses_exact_current_json_host_membership() -> None:
    revision = make_revision(approved_hosts=frozenset({"funder.example"}))
    aggregate, version = models_for(revision)
    rows = [(aggregate, version)]
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(all=Mock(return_value=rows)))
    )

    found = await SqlAlchemySourceAuthorizationRepository(session).find_current_approved_by_host(
        "FUNDER.EXAMPLE."
    )

    assert found == (revision,)
    statement = session.execute.await_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "approved_hosts @>" in sql
    assert GovernanceStatus.APPROVED.value in compiled.params.values()
    assert any("funder.example" in str(value) for value in compiled.params.values())


@pytest.mark.asyncio
async def test_find_current_approved_by_host_returns_empty_when_no_exact_match() -> None:
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(all=Mock(return_value=[])))
    )

    found = await SqlAlchemySourceAuthorizationRepository(session).find_current_approved_by_host(
        "unregistered.example"
    )

    assert found == ()


@pytest.mark.asyncio
async def test_find_current_approved_by_host_rejects_invalid_destination_host() -> None:
    session = SimpleNamespace(execute=AsyncMock())

    with pytest.raises(InvalidValueObject):
        await SqlAlchemySourceAuthorizationRepository(session).find_current_approved_by_host(
            "https://funder.example/apply"
        )

    session.execute.assert_not_awaited()


def test_approved_hosts_has_gin_index_for_jsonb_containment() -> None:
    indexes = {index.name: index for index in SourceAuthorizationVersionModel.__table__.indexes}
    approved_hosts = indexes["ix_source_authorization_versions_approved_hosts_gin"]

    assert approved_hosts.dialect_options["postgresql"]["using"] == "gin"
    assert approved_hosts.dialect_options["postgresql"]["ops"] == {
        "approved_hosts": "jsonb_path_ops"
    }
    compiled = str(CreateIndex(approved_hosts).compile(dialect=postgresql.dialect()))
    assert "USING gin (approved_hosts jsonb_path_ops)" in compiled


@pytest.mark.asyncio
async def test_list_versions_returns_immutable_decisions_newest_first() -> None:
    first = make_revision()
    second = make_revision(
        version=2,
        status=GovernanceStatus.SUSPENDED,
        source_id=first.authorization.source_id,
    )
    third = make_revision(
        version=3,
        status=GovernanceStatus.REVIEW_REQUIRED,
        source_id=first.authorization.source_id,
    )
    current_aggregate, _ = models_for(third)
    version_rows = [models_for(item)[1] for item in (first, second, third)]
    page_rows = [(current_aggregate, row) for row in reversed(version_rows)]
    count_result = SimpleNamespace(scalar_one=Mock(return_value=3))
    page_result = SimpleNamespace(all=Mock(return_value=page_rows))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[count_result, page_result]),
    )

    revisions, total_count = await SqlAlchemySourceAuthorizationRepository(session).list_versions(
        first.authorization.source_id,
        limit=2,
        offset=0,
    )

    assert total_count == 3
    assert tuple(item.version for item in revisions) == (3, 2, 1)
    assert tuple(item.authorization.governance_status for item in revisions) == (
        GovernanceStatus.REVIEW_REQUIRED,
        GovernanceStatus.SUSPENDED,
        GovernanceStatus.APPROVED,
    )
    page_sql = str(session.execute.await_args_list[1].args[0].compile(dialect=postgresql.dialect()))
    assert "ORDER BY source_authorization_versions.version DESC" in page_sql
    assert "LIMIT" in page_sql
    assert "OFFSET" in page_sql


@pytest.mark.asyncio
async def test_list_versions_rejects_invalid_pagination_before_database_access() -> None:
    session = SimpleNamespace(execute=AsyncMock())
    repository = SqlAlchemySourceAuthorizationRepository(session)

    with pytest.raises(ValueError, match="page size"):
        await repository.list_versions(new_entity_id(), limit=0, offset=0)

    with pytest.raises(ValueError, match="offset"):
        await repository.list_versions(new_entity_id(), limit=10, offset=1_001)

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_current_page_returns_only_current_snapshots_and_total_count() -> None:
    approved = make_revision()
    review_required = make_revision(
        status=GovernanceStatus.REVIEW_REQUIRED,
    )
    approved_models = models_for(approved)
    review_models = models_for(review_required)

    count_result = SimpleNamespace(scalar_one=Mock(return_value=2))
    page_result = SimpleNamespace(all=Mock(return_value=[approved_models, review_models]))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[count_result, page_result]),
    )

    revisions, total_count = await SqlAlchemySourceAuthorizationRepository(
        session
    ).list_current_page(status=None, limit=10, offset=0)

    assert total_count == 2
    assert revisions == (approved, review_required)
    assert session.execute.await_count == 2


@pytest.mark.asyncio
async def test_list_current_page_applies_status_filter_to_count_and_page() -> None:
    approved = make_revision()
    approved_models = models_for(approved)
    count_result = SimpleNamespace(scalar_one=Mock(return_value=1))
    page_result = SimpleNamespace(all=Mock(return_value=[approved_models]))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[count_result, page_result]),
    )

    revisions, total_count = await SqlAlchemySourceAuthorizationRepository(
        session
    ).list_current_page(
        status=GovernanceStatus.APPROVED,
        limit=5,
        offset=10,
    )

    assert total_count == 1
    assert revisions == (approved,)
    count_sql = str(
        session.execute.await_args_list[0]
        .args[0]
        .compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    page_sql = str(
        session.execute.await_args_list[1]
        .args[0]
        .compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "current_status" in count_sql
    assert "current_status" in page_sql
    assert "LIMIT" in page_sql
    assert "OFFSET" in page_sql


@pytest.mark.asyncio
async def test_list_current_page_applies_literal_name_search_and_review_cutoff() -> None:
    from datetime import timedelta

    approved = make_revision()
    approved_models = models_for(approved)
    count_result = SimpleNamespace(scalar_one=Mock(return_value=1))
    page_result = SimpleNamespace(all=Mock(return_value=[approved_models]))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[count_result, page_result]),
    )
    cutoff = NOW + timedelta(days=30)

    revisions, total_count = await SqlAlchemySourceAuthorizationRepository(
        session
    ).list_current_page(
        status=GovernanceStatus.APPROVED,
        limit=10,
        offset=0,
        search="  Official_100%  ",
        review_due_before=cutoff,
    )

    assert total_count == 1
    assert revisions == (approved,)
    count_statement = session.execute.await_args_list[0].args[0]
    page_statement = session.execute.await_args_list[1].args[0]
    count_compiled = count_statement.compile(dialect=postgresql.dialect())
    page_compiled = page_statement.compile(dialect=postgresql.dialect())
    assert "source_authorization_versions" in str(count_compiled)
    assert "source_authorization_versions" in str(page_compiled)
    assert "ILIKE" in str(page_compiled)
    assert "ESCAPE" in str(page_compiled)
    assert "review_due_at" in str(page_compiled)
    assert any(value == r"%Official\_100\%%" for value in page_compiled.params.values())
    assert any(value == cutoff for value in page_compiled.params.values())


@pytest.mark.asyncio
async def test_list_current_page_rejects_invalid_search_and_review_cutoff() -> None:
    session = SimpleNamespace(execute=AsyncMock())
    repository = SqlAlchemySourceAuthorizationRepository(session)

    with pytest.raises(ValueError, match="search must not exceed 120"):
        await repository.list_current_page(
            status=None,
            limit=10,
            offset=0,
            search="x" * 121,
        )

    with pytest.raises(ValueError, match="timezone-aware"):
        await repository.list_current_page(
            status=None,
            limit=10,
            offset=0,
            review_due_before=datetime(2027, 1, 1),
        )

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("limit", "offset"),
    [(0, 0), (101, 0), (10, -1), (10, 10_001), (True, 0), (10, True)],
)
async def test_list_current_page_rejects_invalid_pagination(
    limit: int,
    offset: int,
) -> None:
    session = SimpleNamespace(execute=AsyncMock())

    with pytest.raises(ValueError):
        await SqlAlchemySourceAuthorizationRepository(session).list_current_page(
            status=None,
            limit=limit,
            offset=offset,
        )

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_current_page_filters_by_independent_operational_status() -> None:
    count_result = SimpleNamespace(scalar_one=Mock(return_value=1))
    page_result = SimpleNamespace(all=Mock(return_value=[]))
    session = SimpleNamespace(execute=AsyncMock(side_effect=[count_result, page_result]))

    _, total_count = await SqlAlchemySourceAuthorizationRepository(session).list_current_page(
        status=GovernanceStatus.REVIEW_REQUIRED,
        limit=10,
        offset=0,
        operational_status=OperationalStatus.DEGRADED,
    )

    assert total_count == 1
    count_sql = str(
        session.execute.await_args_list[0]
        .args[0]
        .compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    page_sql = str(
        session.execute.await_args_list[1]
        .args[0]
        .compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    for statement in (count_sql, page_sql):
        assert "source_operational_states.status = 'DEGRADED'" in statement
        assert "source_operational_states.source_id" in statement
        assert "source_authorizations.source_id IN" in statement
        assert "source_authorizations.current_status = 'REVIEW_REQUIRED'" in statement


@pytest.mark.asyncio
async def test_list_current_page_rejects_untyped_operational_status_before_database_access() -> (
    None
):
    session = SimpleNamespace(execute=AsyncMock())

    with pytest.raises(ValueError, match="declared operational status"):
        await SqlAlchemySourceAuthorizationRepository(session).list_current_page(
            status=None,
            limit=10,
            offset=0,
            operational_status="DEGRADED",  # type: ignore[arg-type]
        )

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_current_page_combines_operational_status_and_freshness_cutoff() -> None:
    cutoff = datetime(2026, 12, 20, tzinfo=UTC)
    count_result = SimpleNamespace(scalar_one=Mock(return_value=1))
    page_result = SimpleNamespace(all=Mock(return_value=[]))
    session = SimpleNamespace(execute=AsyncMock(side_effect=[count_result, page_result]))

    _, total_count = await SqlAlchemySourceAuthorizationRepository(session).list_current_page(
        status=GovernanceStatus.APPROVED,
        limit=10,
        offset=0,
        operational_status=OperationalStatus.ENABLED,
        operational_observed_before=cutoff,
    )

    assert total_count == 1
    count_sql = str(
        session.execute.await_args_list[0]
        .args[0]
        .compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    page_sql = str(
        session.execute.await_args_list[1]
        .args[0]
        .compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    for statement in (count_sql, page_sql):
        assert "source_operational_states.status = 'ENABLED'" in statement
        assert "source_operational_states.observed_at <=" in statement
        assert "source_authorizations.current_status = 'APPROVED'" in statement


@pytest.mark.asyncio
async def test_list_current_page_rejects_naive_operational_observation_cutoff() -> None:
    session = SimpleNamespace(execute=AsyncMock())

    with pytest.raises(ValueError, match="observation cutoff must be timezone-aware"):
        await SqlAlchemySourceAuthorizationRepository(session).list_current_page(
            status=None,
            limit=10,
            offset=0,
            operational_observed_before=datetime(2026, 12, 25),
        )

    session.execute.assert_not_awaited()
