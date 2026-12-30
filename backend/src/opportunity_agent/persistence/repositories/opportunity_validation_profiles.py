"""SQLAlchemy repository for immutable opportunity-validation profile revisions."""

from datetime import datetime
from typing import cast
from uuid import UUID

from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from opportunity_agent.domain.shared.errors import (
    DomainError,
    InvalidValueObject,
    InvariantViolation,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)
from opportunity_agent.domain.validation.entities.opportunity_validation_rule_set import (
    OpportunityValidationRuleSet,
)
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)
from opportunity_agent.persistence.errors import (
    OpportunityValidationProfileConflict,
    PersistenceConcurrencyConflict,
    PersistenceMappingError,
    PersistenceResourceNotFound,
)
from opportunity_agent.persistence.models.opportunity_validation_profiles import (
    OpportunityValidationProfileModel,
    OpportunityValidationProfileRevisionModel,
)


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _field_paths_to_json(paths: tuple[str, ...]) -> list[str]:
    """Serialize validated dotted field paths in their domain order."""
    return list(paths)


def _field_paths_from_json(value: object, *, field_name: str) -> tuple[str, ...]:
    """Restore an exact JSON string array; domain validation checks its semantics."""
    if not isinstance(value, list):
        raise PersistenceMappingError(
            f"Stored validation profile {field_name} must be a string array."
        )
    items = cast(list[object], value)
    if any(type(item) is not str for item in items):
        raise PersistenceMappingError(
            f"Stored validation profile {field_name} must be a string array."
        )
    return tuple(cast(str, item) for item in items)


def _profile_revision_to_model(
    revision: OpportunityValidationProfileRevision,
) -> OpportunityValidationProfileRevisionModel:
    """Map one validated domain revision to its append-only row."""
    return OpportunityValidationProfileRevisionModel(
        profile_id=_uuid(revision.profile_id),
        revision=revision.revision,
        status=revision.status.value,
        required_fields=_field_paths_to_json(revision.rule_set.required_fields),
        critical_fields=_field_paths_to_json(revision.rule_set.critical_fields),
        recorded_at=revision.recorded_at,
        decided_by=revision.decided_by,
        change_reason=revision.change_reason,
        reviewed_at=revision.reviewed_at,
    )


def opportunity_validation_profile_revision_from_models(
    aggregate: OpportunityValidationProfileModel,
    version: OpportunityValidationProfileRevisionModel,
) -> OpportunityValidationProfileRevision:
    """Reconstruct a domain revision and verify its current-aggregate pointer."""
    if aggregate.profile_id != version.profile_id:
        raise PersistenceMappingError("Validation profile aggregate and revision do not match.")
    if aggregate.current_revision < version.revision:
        raise PersistenceMappingError("Validation profile current revision precedes its history.")
    if (
        aggregate.current_revision == version.revision
        and aggregate.current_status != version.status
    ):
        raise PersistenceMappingError(
            "Validation profile current status does not match its revision."
        )
    try:
        rule_set = OpportunityValidationRuleSet(
            category=aggregate.category,
            version=aggregate.profile_version,
            required_fields=_field_paths_from_json(
                version.required_fields,
                field_name="required_fields",
            ),
            critical_fields=_field_paths_from_json(
                version.critical_fields,
                field_name="critical_fields",
            ),
        )
        return OpportunityValidationProfileRevision(
            profile_id=EntityId(version.profile_id),
            revision=version.revision,
            rule_set=rule_set,
            context_key=aggregate.context_key,
            status=OpportunityValidationProfileStatus(version.status),
            recorded_at=version.recorded_at,
            decided_by=version.decided_by,
            change_reason=version.change_reason,
            reviewed_at=version.reviewed_at,
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored opportunity-validation profile revision cannot be reconstructed."
        ) from error


class SqlAlchemyOpportunityValidationProfileRepository:
    """Version-aware owner-governed registry for validation policy definitions."""

    _TRANSITIONS = {
        OpportunityValidationProfileStatus.DRAFT: OpportunityValidationProfileStatus.IN_REVIEW,
        OpportunityValidationProfileStatus.IN_REVIEW: OpportunityValidationProfileStatus.APPROVED,
        OpportunityValidationProfileStatus.APPROVED: OpportunityValidationProfileStatus.RETIRED,
    }

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_current(
        self,
        profile_id: EntityId,
        *,
        for_update: bool = False,
    ) -> OpportunityValidationProfileRevision | None:
        statement = (
            select(OpportunityValidationProfileModel, OpportunityValidationProfileRevisionModel)
            .join(
                OpportunityValidationProfileRevisionModel,
                (
                    OpportunityValidationProfileRevisionModel.profile_id
                    == OpportunityValidationProfileModel.profile_id
                )
                & (
                    OpportunityValidationProfileRevisionModel.revision
                    == OpportunityValidationProfileModel.current_revision
                )
                & (
                    OpportunityValidationProfileRevisionModel.status
                    == OpportunityValidationProfileModel.current_status
                ),
            )
            .where(OpportunityValidationProfileModel.profile_id == _uuid(profile_id))
        )
        if for_update:
            statement = statement.with_for_update(of=OpportunityValidationProfileModel)
        result = await self._session.execute(statement)
        row = result.one_or_none()
        if row is None:
            return None
        aggregate, version = row
        return opportunity_validation_profile_revision_from_models(aggregate, version)

    async def get_approved(
        self,
        *,
        category: str,
        context_key: str,
        at: datetime,
        for_update: bool = False,
    ) -> OpportunityValidationProfileRevision | None:
        """Return only a current approved profile reviewed no later than evaluation time."""
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("Validation profile lookup timestamp must be timezone-aware.")
        normalized_category = category.strip().casefold()
        normalized_context = context_key.strip().casefold()
        statement = (
            select(OpportunityValidationProfileModel, OpportunityValidationProfileRevisionModel)
            .join(
                OpportunityValidationProfileRevisionModel,
                (
                    OpportunityValidationProfileRevisionModel.profile_id
                    == OpportunityValidationProfileModel.profile_id
                )
                & (
                    OpportunityValidationProfileRevisionModel.revision
                    == OpportunityValidationProfileModel.current_revision
                )
                & (
                    OpportunityValidationProfileRevisionModel.status
                    == OpportunityValidationProfileModel.current_status
                ),
            )
            .where(
                OpportunityValidationProfileModel.category == normalized_category,
                OpportunityValidationProfileModel.context_key == normalized_context,
                OpportunityValidationProfileModel.current_status
                == OpportunityValidationProfileStatus.APPROVED.value,
                OpportunityValidationProfileRevisionModel.reviewed_at <= at,
            )
        )
        if for_update:
            statement = statement.with_for_update(of=OpportunityValidationProfileModel)
        result = await self._session.execute(statement)
        rows = result.all()
        if len(rows) > 1:
            raise InvariantViolation(
                "MULTIPLE_APPROVED_VALIDATION_PROFILES",
                "More than one current approved profile exists for a category/context pair.",
            )
        if not rows:
            return None
        aggregate, version = rows[0]
        return opportunity_validation_profile_revision_from_models(aggregate, version)

    async def get_approved_version(
        self,
        profile_id: EntityId,
        revision: int,
        *,
        at: datetime,
        for_update: bool = False,
    ) -> OpportunityValidationProfileRevision | None:
        """Resolve an exact approved revision using its historical effective interval.

        A later lifecycle revision ends the approval interval only at its own recorded_at.
        This permits a delayed assessment to use the profile that was approved at the
        assessment timestamp, even if that profile has since been retired.
        """
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("Validation profile lookup timestamp must be timezone-aware.")
        profile_uuid = _uuid(profile_id)
        later_revision = exists(
            select(1).where(
                OpportunityValidationProfileRevisionModel.profile_id == profile_uuid,
                OpportunityValidationProfileRevisionModel.revision > revision,
                OpportunityValidationProfileRevisionModel.recorded_at <= at,
            )
        )
        statement = (
            select(OpportunityValidationProfileModel, OpportunityValidationProfileRevisionModel)
            .join(
                OpportunityValidationProfileRevisionModel,
                OpportunityValidationProfileRevisionModel.profile_id
                == OpportunityValidationProfileModel.profile_id,
            )
            .where(
                OpportunityValidationProfileModel.profile_id == profile_uuid,
                OpportunityValidationProfileRevisionModel.revision == revision,
                OpportunityValidationProfileRevisionModel.status
                == OpportunityValidationProfileStatus.APPROVED.value,
                OpportunityValidationProfileRevisionModel.reviewed_at <= at,
                OpportunityValidationProfileRevisionModel.recorded_at <= at,
                ~later_revision,
            )
        )
        if for_update:
            statement = statement.with_for_update(of=OpportunityValidationProfileModel)
        result = await self._session.execute(statement)
        row = result.one_or_none()
        if row is None:
            return None
        aggregate, version = row
        return opportunity_validation_profile_revision_from_models(aggregate, version)

    async def list_current_page(
        self,
        *,
        category: str | None,
        context_key: str | None,
        status: OpportunityValidationProfileStatus | None,
        limit: int,
        offset: int,
    ) -> tuple[tuple[OpportunityValidationProfileRevision, ...], int]:
        conditions: list[ColumnElement[bool]] = []
        if category is not None:
            conditions.append(
                OpportunityValidationProfileModel.category == category.strip().casefold()
            )
        if context_key is not None:
            conditions.append(
                OpportunityValidationProfileModel.context_key == context_key.strip().casefold()
            )
        if status is not None:
            conditions.append(OpportunityValidationProfileModel.current_status == status.value)
        count_result = await self._session.execute(
            select(func.count()).select_from(OpportunityValidationProfileModel).where(*conditions)
        )
        total = int(count_result.scalar_one())
        statement = (
            select(OpportunityValidationProfileModel, OpportunityValidationProfileRevisionModel)
            .join(
                OpportunityValidationProfileRevisionModel,
                (
                    OpportunityValidationProfileRevisionModel.profile_id
                    == OpportunityValidationProfileModel.profile_id
                )
                & (
                    OpportunityValidationProfileRevisionModel.revision
                    == OpportunityValidationProfileModel.current_revision
                )
                & (
                    OpportunityValidationProfileRevisionModel.status
                    == OpportunityValidationProfileModel.current_status
                ),
            )
            .where(*conditions)
            .order_by(
                OpportunityValidationProfileModel.category,
                OpportunityValidationProfileModel.context_key,
                OpportunityValidationProfileModel.profile_version,
                OpportunityValidationProfileModel.profile_id,
            )
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(statement)
        rows = result.all()
        return (
            tuple(opportunity_validation_profile_revision_from_models(*row) for row in rows),
            total,
        )

    async def get_version(
        self,
        profile_id: EntityId,
        revision: int,
    ) -> OpportunityValidationProfileRevision | None:
        statement = (
            select(OpportunityValidationProfileModel, OpportunityValidationProfileRevisionModel)
            .join(
                OpportunityValidationProfileRevisionModel,
                OpportunityValidationProfileRevisionModel.profile_id
                == OpportunityValidationProfileModel.profile_id,
            )
            .where(
                OpportunityValidationProfileModel.profile_id == _uuid(profile_id),
                OpportunityValidationProfileRevisionModel.revision == revision,
            )
        )
        result = await self._session.execute(statement)
        row = result.one_or_none()
        if row is None:
            return None
        aggregate, version = row
        return opportunity_validation_profile_revision_from_models(aggregate, version)

    async def list_versions(
        self,
        profile_id: EntityId,
        *,
        limit: int,
        offset: int,
    ) -> tuple[tuple[OpportunityValidationProfileRevision, ...], int]:
        aggregate_result = await self._session.execute(
            select(OpportunityValidationProfileModel).where(
                OpportunityValidationProfileModel.profile_id == _uuid(profile_id)
            )
        )
        aggregate = aggregate_result.scalar_one_or_none()
        if aggregate is None:
            return (), 0
        count_result = await self._session.execute(
            select(func.count())
            .select_from(OpportunityValidationProfileRevisionModel)
            .where(OpportunityValidationProfileRevisionModel.profile_id == _uuid(profile_id))
        )
        total = int(count_result.scalar_one())
        result = await self._session.execute(
            select(OpportunityValidationProfileRevisionModel)
            .where(OpportunityValidationProfileRevisionModel.profile_id == _uuid(profile_id))
            .order_by(OpportunityValidationProfileRevisionModel.revision.desc())
            .limit(limit)
            .offset(offset)
        )
        versions = tuple(result.scalars().all())
        return (
            tuple(
                opportunity_validation_profile_revision_from_models(aggregate, version)
                for version in versions
            ),
            total,
        )

    async def add_initial(self, revision: OpportunityValidationProfileRevision) -> None:
        """Create an immutable profile identity with an initial DRAFT revision only."""
        if (
            revision.revision != 1
            or revision.status is not OpportunityValidationProfileStatus.DRAFT
        ):
            raise InvariantViolation(
                "VALIDATION_PROFILE_INITIAL_REVISION_INVALID",
                "A new validation profile must begin as revision-one DRAFT.",
            )
        profile_id = _uuid(revision.profile_id)
        result = await self._session.execute(
            select(OpportunityValidationProfileModel.profile_id).where(
                OpportunityValidationProfileModel.profile_id == profile_id
            )
        )
        if result.scalar_one_or_none() is not None:
            raise OpportunityValidationProfileConflict()
        aggregate = OpportunityValidationProfileModel(
            profile_id=profile_id,
            category=revision.rule_set.category,
            profile_version=revision.rule_set.version,
            context_key=revision.context_key,
            current_revision=revision.revision,
            current_status=revision.status.value,
            created_at=revision.recorded_at,
        )
        self._session.add(aggregate)
        try:
            await self._session.flush()
            self._session.add(_profile_revision_to_model(revision))
            await self._session.flush()
        except IntegrityError as error:
            raise OpportunityValidationProfileConflict() from error

    async def add_revision(
        self,
        revision: OpportunityValidationProfileRevision,
        *,
        expected_previous_revision: int,
    ) -> None:
        """Append one allowed state transition with optimistic concurrency protection."""
        profile_id = _uuid(revision.profile_id)
        result = await self._session.execute(
            select(OpportunityValidationProfileModel)
            .where(OpportunityValidationProfileModel.profile_id == profile_id)
            .with_for_update()
        )
        aggregate = result.scalar_one_or_none()
        if aggregate is None:
            raise PersistenceResourceNotFound("OpportunityValidationProfile", str(profile_id))
        if aggregate.current_revision != expected_previous_revision:
            raise PersistenceConcurrencyConflict(
                "The validation profile changed before the requested revision was recorded."
            )
        previous = await self.get_current(revision.profile_id)
        if previous is None:
            raise PersistenceResourceNotFound("OpportunityValidationProfile", str(profile_id))
        if revision.revision != aggregate.current_revision + 1:
            raise InvariantViolation(
                "VALIDATION_PROFILE_REVISION_NUMBER_MISMATCH",
                "A validation profile revision must increment the current revision by one.",
            )
        if revision.rule_set != previous.rule_set or revision.context_key != previous.context_key:
            raise InvariantViolation(
                "VALIDATION_PROFILE_RULES_ARE_IMMUTABLE",
                "Changing a profile definition requires a new profile identity and version.",
            )
        expected_status = self._TRANSITIONS.get(previous.status)
        if revision.status is not expected_status:
            raise InvariantViolation(
                "VALIDATION_PROFILE_TRANSITION_NOT_ALLOWED",
                "The persisted profile revision is not a valid lifecycle transition.",
            )
        aggregate.current_revision = revision.revision
        aggregate.current_status = revision.status.value
        try:
            await self._session.flush()
            self._session.add(_profile_revision_to_model(revision))
            await self._session.flush()
        except IntegrityError as error:
            raise OpportunityValidationProfileConflict() from error


__all__ = [
    "SqlAlchemyOpportunityValidationProfileRepository",
    "opportunity_validation_profile_revision_from_models",
]
