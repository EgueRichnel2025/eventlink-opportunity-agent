"""SQLAlchemy repository for immutable source authorization decisions."""

from datetime import datetime
from typing import cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from opportunity_agent.domain.shared.errors import (
    DomainError,
    InvariantViolation,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects import normalize_approved_host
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
    SourceOperationalStateModel,
)


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _scope_to_json(scope: ApprovedScope | None) -> list[dict[str, str]] | None:
    if scope is None:
        return None
    return [
        {
            "access_method": use.access_method.value,
            "operation": use.operation.value,
            "content_type": use.content_type,
            "purpose": use.purpose,
        }
        for use in sorted(
            scope.uses,
            key=lambda item: (
                item.access_method.value,
                item.operation.value,
                item.content_type,
                item.purpose,
            ),
        )
    ]


def _scope_from_json(value: object) -> ApprovedScope | None:
    if value is None:
        return None
    if not isinstance(value, list):
        raise PersistenceMappingError("Stored approved scope must be a JSON array or null.")
    uses: list[ApprovedUse] = []
    required_fields = {"access_method", "operation", "content_type", "purpose"}
    entries = cast(list[object], value)
    for entry in entries:
        if not isinstance(entry, dict):
            raise PersistenceMappingError("Stored approved scope has an invalid entry shape.")
        payload = cast(dict[str, object], entry)
        if set(payload) != required_fields:
            raise PersistenceMappingError("Stored approved scope has an invalid entry shape.")
        access_method = payload.get("access_method")
        operation = payload.get("operation")
        content_type = payload.get("content_type")
        purpose = payload.get("purpose")
        if not all(
            isinstance(item, str) for item in (access_method, operation, content_type, purpose)
        ):
            raise PersistenceMappingError("Stored approved scope has non-string values.")
        try:
            uses.append(
                ApprovedUse(
                    access_method=SourceAccessMethod(access_method),
                    operation=SourceOperation(operation),
                    content_type=cast(str, content_type),
                    purpose=cast(str, purpose),
                )
            )
        except (DomainError, TypeError, ValueError) as error:
            raise PersistenceMappingError(
                "Stored approved scope contains an invalid use."
            ) from error
    try:
        return ApprovedScope(uses=frozenset(uses))
    except DomainError as error:
        raise PersistenceMappingError("Stored approved scope is invalid.") from error


def _authoritative_fields_to_json(
    grants: frozenset[AuthoritativeFieldGrant],
) -> list[dict[str, str]]:
    """Serialize reviewed category/field authority declarations deterministically."""
    return [
        {
            "category": grant.category,
            "field_path": grant.field_path,
            "basis": grant.basis.value,
            "basis_reference": grant.basis_reference,
        }
        for grant in sorted(
            grants,
            key=lambda item: (
                item.category,
                item.field_path,
                item.basis.value,
                item.basis_reference,
            ),
        )
    ]


def _authoritative_fields_from_json(value: object) -> frozenset[AuthoritativeFieldGrant]:
    """Restore only exact, documented, category-specific authority declarations."""
    if not isinstance(value, list):
        raise PersistenceMappingError("Stored authoritative fields must be a JSON array.")
    grants: list[AuthoritativeFieldGrant] = []
    expected_keys = {"category", "field_path", "basis", "basis_reference"}
    for entry in cast(list[object], value):
        if not isinstance(entry, dict):
            raise PersistenceMappingError("Stored authoritative field has an invalid shape.")
        payload = cast(dict[str, object], entry)
        if set(payload) != expected_keys or any(
            type(payload.get(key)) is not str for key in expected_keys
        ):
            raise PersistenceMappingError("Stored authoritative field has an invalid shape.")
        try:
            grants.append(
                AuthoritativeFieldGrant(
                    category=cast(str, payload["category"]),
                    field_path=cast(str, payload["field_path"]),
                    basis=FieldAuthorityBasis(cast(str, payload["basis"])),
                    basis_reference=cast(str, payload["basis_reference"]),
                )
            )
        except (DomainError, TypeError, ValueError) as error:
            raise PersistenceMappingError(
                "Stored authoritative field declaration is invalid."
            ) from error
    normalized = frozenset(grants)
    if len(normalized) != len(grants):
        raise PersistenceMappingError("Stored authoritative field declarations contain duplicates.")
    return normalized


def _approved_hosts_to_json(hosts: frozenset[str]) -> list[str]:
    """Return normalized exact hosts in deterministic order."""
    return sorted(hosts)


def _approved_hosts_from_json(value: object) -> frozenset[str]:
    """Restore a strict JSON array of approved exact hostnames."""
    if not isinstance(value, list):
        raise PersistenceMappingError("Stored approved hosts must be a JSON string array.")
    items = cast(list[object], value)
    if not all(isinstance(item, str) for item in items):
        raise PersistenceMappingError("Stored approved hosts must be a JSON string array.")
    string_items = cast(list[str], items)
    try:
        normalized = frozenset(normalize_approved_host(item) for item in string_items)
    except DomainError as error:
        raise PersistenceMappingError(
            "Stored approved hosts contain an invalid hostname."
        ) from error
    if len(normalized) != len(string_items):
        raise PersistenceMappingError("Stored approved hosts contain duplicate normalized names.")
    return normalized


def _authorization_revision_to_model(
    revision: SourceAuthorizationRevision,
) -> SourceAuthorizationVersionModel:
    authorization = revision.authorization
    return SourceAuthorizationVersionModel(
        source_id=_uuid(authorization.source_id),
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


def source_authorization_revision_from_models(
    aggregate: SourceAuthorizationModel,
    version: SourceAuthorizationVersionModel,
) -> SourceAuthorizationRevision:
    """Reconstruct one authorization revision and verify its aggregate pointer."""
    if aggregate.source_id != version.source_id:
        raise PersistenceMappingError("Source authorization aggregate and version do not match.")
    if aggregate.current_version < version.version:
        raise PersistenceMappingError("Source authorization current version precedes its history.")
    if aggregate.current_version == version.version and aggregate.current_status != (
        version.governance_status
    ):
        raise PersistenceMappingError(
            "Source authorization current status does not match its version."
        )
    try:
        authorization = SourceAuthorization(
            source_id=EntityId(version.source_id),
            source_name=version.source_name,
            governance_status=GovernanceStatus(version.governance_status),
            approved_scope=_scope_from_json(version.approved_scope),
            approved_hosts=_approved_hosts_from_json(version.approved_hosts),
            authoritative_fields=_authoritative_fields_from_json(version.authoritative_fields),
            policy_reference=version.policy_reference,
            policy_version=version.policy_version,
            reviewed_at=version.reviewed_at,
            review_due_at=version.review_due_at,
        )
        return SourceAuthorizationRevision(
            authorization=authorization,
            version=version.version,
            recorded_at=version.recorded_at,
            decided_by=version.decided_by,
            change_reason=version.change_reason,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored source authorization cannot be reconstructed."
        ) from error


class SqlAlchemySourceAuthorizationRepository:
    """Version-aware registry for approved, suspended and rejected source decisions."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_current(
        self,
        source_id: EntityId,
        *,
        for_update: bool = False,
    ) -> SourceAuthorizationRevision | None:
        statement = (
            select(SourceAuthorizationModel, SourceAuthorizationVersionModel)
            .join(
                SourceAuthorizationVersionModel,
                (SourceAuthorizationVersionModel.source_id == SourceAuthorizationModel.source_id)
                & (
                    SourceAuthorizationVersionModel.version
                    == SourceAuthorizationModel.current_version
                )
                & (
                    SourceAuthorizationVersionModel.governance_status
                    == SourceAuthorizationModel.current_status
                ),
            )
            .where(SourceAuthorizationModel.source_id == _uuid(source_id))
        )
        if for_update:
            statement = statement.with_for_update(of=SourceAuthorizationModel)
        result = await self._session.execute(statement)
        row = result.one_or_none()
        if row is None:
            return None
        aggregate, version = row
        return source_authorization_revision_from_models(aggregate, version)

    async def list_current_page(
        self,
        *,
        status: GovernanceStatus | None,
        limit: int,
        offset: int,
        search: str | None = None,
        review_due_before: datetime | None = None,
        operational_status: OperationalStatus | None = None,
        operational_observed_before: datetime | None = None,
    ) -> tuple[tuple[SourceAuthorizationRevision, ...], int]:
        """List current registry snapshots without exposing historical revisions."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Source registry page size must be between 1 and 100.")
        if type(offset) is not int or not 0 <= offset <= 10_000:
            raise ValueError("Source registry offset must be between 0 and 10000.")
        normalized_search = None if search is None else search.strip()
        if normalized_search is not None and len(normalized_search) > 120:
            raise ValueError("Source registry search must not exceed 120 characters.")
        if review_due_before is not None and (
            review_due_before.tzinfo is None or review_due_before.utcoffset() is None
        ):
            raise ValueError("Source review cutoff must be timezone-aware.")
        if operational_status is not None and type(operational_status) is not OperationalStatus:
            raise ValueError(
                "Source registry operational status must be a declared operational status."
            )
        if operational_observed_before is not None and (
            operational_observed_before.tzinfo is None
            or operational_observed_before.utcoffset() is None
        ):
            raise ValueError("Source operational observation cutoff must be timezone-aware.")

        filters: list[ColumnElement[bool]] = []
        if status is not None:
            filters.append(SourceAuthorizationModel.current_status == status.value)
        if normalized_search:
            escaped_search = (
                normalized_search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            )
            filters.append(
                SourceAuthorizationVersionModel.source_name.ilike(
                    f"%{escaped_search}%",
                    escape="\\",
                )
            )
        if review_due_before is not None:
            filters.append(SourceAuthorizationVersionModel.review_due_at <= review_due_before)
        operational_state_filters: list[ColumnElement[bool]] = []
        if operational_status is not None:
            operational_state_filters.append(
                SourceOperationalStateModel.status == operational_status.value
            )
        if operational_observed_before is not None:
            operational_state_filters.append(
                SourceOperationalStateModel.observed_at <= operational_observed_before
            )
        if operational_state_filters:
            filters.append(
                SourceAuthorizationModel.source_id.in_(
                    select(SourceOperationalStateModel.source_id).where(*operational_state_filters)
                )
            )

        current_version_condition = (
            (SourceAuthorizationVersionModel.source_id == SourceAuthorizationModel.source_id)
            & (SourceAuthorizationVersionModel.version == SourceAuthorizationModel.current_version)
            & (
                SourceAuthorizationVersionModel.governance_status
                == SourceAuthorizationModel.current_status
            )
        )
        count_statement = (
            select(func.count())
            .select_from(SourceAuthorizationModel)
            .join(SourceAuthorizationVersionModel, current_version_condition)
        )
        page_statement = (
            select(SourceAuthorizationModel, SourceAuthorizationVersionModel)
            .join(SourceAuthorizationVersionModel, current_version_condition)
            .order_by(
                SourceAuthorizationModel.created_at.desc(),
                SourceAuthorizationModel.source_id.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        if filters:
            count_statement = count_statement.where(*filters)
            page_statement = page_statement.where(*filters)

        count_result = await self._session.execute(count_statement)
        total_count = count_result.scalar_one()
        page_result = await self._session.execute(page_statement)
        rows = page_result.all()
        revisions = tuple(
            source_authorization_revision_from_models(aggregate, version)
            for aggregate, version in rows
        )
        return revisions, total_count

    async def find_current_approved_by_host(
        self,
        host: str,
    ) -> tuple[SourceAuthorizationRevision, ...]:
        """Find current approved entries with exact JSON-array hostname membership."""
        normalized_host = normalize_approved_host(host)
        statement = (
            select(SourceAuthorizationModel, SourceAuthorizationVersionModel)
            .join(
                SourceAuthorizationVersionModel,
                (SourceAuthorizationVersionModel.source_id == SourceAuthorizationModel.source_id)
                & (
                    SourceAuthorizationVersionModel.version
                    == SourceAuthorizationModel.current_version
                )
                & (
                    SourceAuthorizationVersionModel.governance_status
                    == SourceAuthorizationModel.current_status
                ),
            )
            .where(
                SourceAuthorizationModel.current_status == GovernanceStatus.APPROVED.value,
                SourceAuthorizationVersionModel.approved_hosts.contains([normalized_host]),
            )
            .order_by(SourceAuthorizationModel.source_id)
        )
        result = await self._session.execute(statement)
        rows = result.all()
        return tuple(
            source_authorization_revision_from_models(aggregate, version)
            for aggregate, version in rows
        )

    async def get_version(
        self,
        source_id: EntityId,
        version: int,
    ) -> SourceAuthorizationRevision | None:
        statement = (
            select(SourceAuthorizationModel, SourceAuthorizationVersionModel)
            .join(
                SourceAuthorizationVersionModel,
                SourceAuthorizationVersionModel.source_id == SourceAuthorizationModel.source_id,
            )
            .where(
                SourceAuthorizationModel.source_id == _uuid(source_id),
                SourceAuthorizationVersionModel.version == version,
            )
        )
        result = await self._session.execute(statement)
        row = result.one_or_none()
        if row is None:
            return None
        aggregate, version_model = row
        return source_authorization_revision_from_models(aggregate, version_model)

    async def list_versions(
        self,
        source_id: EntityId,
        *,
        limit: int,
        offset: int,
    ) -> tuple[tuple[SourceAuthorizationRevision, ...], int]:
        """Read immutable authorization decisions for one source, newest-first."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Source history page size must be between 1 and 100.")
        if type(offset) is not int or not 0 <= offset <= 1_000:
            raise ValueError("Source history offset must be between 0 and 1000.")

        normalized_source_id = _uuid(source_id)
        count_result = await self._session.execute(
            select(func.count())
            .select_from(SourceAuthorizationVersionModel)
            .where(SourceAuthorizationVersionModel.source_id == normalized_source_id)
        )
        total_count = count_result.scalar_one()
        page_result = await self._session.execute(
            select(SourceAuthorizationModel, SourceAuthorizationVersionModel)
            .join(
                SourceAuthorizationVersionModel,
                SourceAuthorizationVersionModel.source_id == SourceAuthorizationModel.source_id,
            )
            .where(SourceAuthorizationModel.source_id == normalized_source_id)
            .order_by(SourceAuthorizationVersionModel.version.desc())
            .limit(limit)
            .offset(offset)
        )
        revisions = tuple(
            source_authorization_revision_from_models(aggregate, version)
            for aggregate, version in page_result.all()
        )
        return revisions, total_count

    async def add_initial(self, revision: SourceAuthorizationRevision) -> None:
        """Create a source registry row and its version-one decision."""
        if revision.version != 1:
            raise InvariantViolation(
                "SOURCE_AUTHORIZATION_INITIAL_VERSION_INVALID",
                "A new source authorization must begin at version one.",
            )
        source_id = _uuid(revision.authorization.source_id)
        result = await self._session.execute(
            select(SourceAuthorizationModel.source_id).where(
                SourceAuthorizationModel.source_id == source_id
            )
        )
        if result.scalar_one_or_none() is not None:
            raise SourceAuthorizationConflict()
        self._session.add(
            SourceAuthorizationModel(
                source_id=source_id,
                current_version=revision.version,
                current_status=revision.authorization.governance_status.value,
                created_at=revision.recorded_at,
            )
        )
        await self._session.flush()
        self._session.add(_authorization_revision_to_model(revision))
        await self._session.flush()

    async def add_revision(
        self,
        revision: SourceAuthorizationRevision,
        *,
        expected_previous_version: int,
    ) -> None:
        """Lock the source registry row and atomically append a governance decision."""
        source_id = _uuid(revision.authorization.source_id)
        result = await self._session.execute(
            select(SourceAuthorizationModel)
            .where(SourceAuthorizationModel.source_id == source_id)
            .with_for_update()
        )
        aggregate = result.scalar_one_or_none()
        if aggregate is None:
            raise PersistenceResourceNotFound("SourceAuthorization", str(source_id))
        if aggregate.current_version != expected_previous_version:
            raise PersistenceConcurrencyConflict(
                "The source authorization changed before the requested revision was recorded."
            )
        if revision.version != aggregate.current_version + 1:
            raise InvariantViolation(
                "SOURCE_AUTHORIZATION_REVISION_NUMBER_MISMATCH",
                "A source authorization revision must increment the current version by one.",
            )
        aggregate.current_version = revision.version
        aggregate.current_status = revision.authorization.governance_status.value
        await self._session.flush()
        self._session.add(_authorization_revision_to_model(revision))
        await self._session.flush()
