"""SQLAlchemy repositories for immutable SourceItem and CanonicalOpportunity versions."""

from datetime import date, datetime
from typing import cast
from uuid import UUID

from sqlalchemy import DateTime, and_, case, exists, func, or_, select, text
from sqlalchemy import cast as sql_cast
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession

from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_classification import (
    ClassificationEvidence,
    OpportunityClassification,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_status import (
    OpportunityStatus,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import DomainError, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.shared.value_objects.language_code import LanguageCode
from opportunity_agent.domain.source_items.entities.source_item import (
    CompletenessAssessment,
    SourceItem,
    TemporalPoint,
)
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.persistence.errors import (
    PersistenceConcurrencyConflict,
    PersistenceMappingError,
    PersistenceResourceNotFound,
    SourceItemIdentityAmbiguity,
    SourceItemIdentityConflict,
)
from opportunity_agent.persistence.models.catalog import (
    CanonicalOpportunityModel,
    CanonicalOpportunitySourceLinkModel,
    CanonicalOpportunityVersionModel,
    SourceItemModel,
    SourceItemVersionModel,
)
from opportunity_agent.persistence.models.himalayas_listing_status import (
    HimalayasListingStatusModel,
)
from opportunity_agent.persistence.models.jobicy_listing_status import JobicyListingStatusModel


def _uuid(value: EntityId) -> UUID:
    return cast(UUID, value)


def _temporal_columns(
    value: TemporalPoint | None,
) -> tuple[date | None, datetime | None]:
    """Preserve whether a source supplied a calendar date or a precise instant."""
    if isinstance(value, datetime):
        return None, value
    if isinstance(value, date):
        return value, None
    return None, None


def _temporal_value(
    calendar_date: date | None,
    instant: datetime | None,
    *,
    field: str,
) -> TemporalPoint | None:
    if calendar_date is not None and instant is not None:
        raise PersistenceMappingError(
            f"Stored {field} must be either a calendar date or an instant, not both."
        )
    return instant if instant is not None else calendar_date


def _completeness_to_json(value: CompletenessAssessment) -> dict[str, object]:
    return {
        "missing_fields": sorted(value.missing_fields),
        "is_truncated": value.is_truncated,
        "limitations": list(value.limitations),
    }


def _completeness_from_json(value: object) -> CompletenessAssessment:
    if not isinstance(value, dict):
        raise PersistenceMappingError("Stored source completeness must be a JSON object.")
    payload = cast(dict[str, object], value)
    missing_fields = payload.get("missing_fields")
    is_truncated = payload.get("is_truncated")
    limitations = payload.get("limitations")
    if (
        not isinstance(missing_fields, list)
        or not all(isinstance(item, str) for item in cast(list[object], missing_fields))
        or type(is_truncated) is not bool
        or not isinstance(limitations, list)
        or not all(isinstance(item, str) for item in cast(list[object], limitations))
    ):
        raise PersistenceMappingError("Stored source completeness has an invalid shape.")
    typed_missing = cast(list[str], missing_fields)
    typed_limitations = cast(list[str], limitations)
    try:
        return CompletenessAssessment(
            missing_fields=frozenset(typed_missing),
            is_truncated=is_truncated,
            limitations=tuple(typed_limitations),
        )
    except DomainError as error:
        raise PersistenceMappingError("Stored source completeness is invalid.") from error


def _source_version_to_model(item: SourceItem) -> SourceItemVersionModel:
    published_date, published_instant = _temporal_columns(item.published_at)
    source_updated_date, source_updated_instant = _temporal_columns(item.source_updated_at)
    return SourceItemVersionModel(
        source_item_id=_uuid(item.source_item_id),
        version=item.version,
        connector_id=item.provenance.connector_id,
        original_url=item.provenance.original_url,
        query_id=_uuid(item.provenance.query_id) if item.provenance.query_id else None,
        job_id=_uuid(item.provenance.job_id) if item.provenance.job_id else None,
        retrieved_at=item.retrieved_at,
        content_fingerprint=item.content_fingerprint,
        title=item.title,
        snippet=item.snippet,
        normalized_text=item.normalized_text,
        author_label=item.author_label,
        raw_content_ref=item.raw_content_ref,
        content_type=item.content_type,
        language_code=str(item.language) if item.language is not None else None,
        published_at_date=published_date,
        published_at_instant=published_instant,
        source_updated_at_date=source_updated_date,
        source_updated_at_instant=source_updated_instant,
        completeness=_completeness_to_json(item.completeness),
    )


def source_item_from_models(
    identity_model: SourceItemModel,
    version_model: SourceItemVersionModel,
) -> SourceItem:
    """Reconstruct a typed SourceItem from its stable identity and one immutable version."""
    if identity_model.source_item_id != version_model.source_item_id:
        raise PersistenceMappingError("Source item identity and version rows do not match.")
    try:
        source_id = EntityId(identity_model.source_id)
        identity = SourceIdentity(
            source_id=source_id,
            external_item_id=identity_model.external_item_id,
            canonical_url=identity_model.canonical_url,
        )
        provenance = SourceProvenance(
            source_id=source_id,
            connector_id=version_model.connector_id,
            original_url=version_model.original_url,
            retrieved_at=version_model.retrieved_at,
            query_id=EntityId(version_model.query_id) if version_model.query_id else None,
            job_id=EntityId(version_model.job_id) if version_model.job_id else None,
        )
        language = (
            LanguageCode(version_model.language_code)
            if version_model.language_code is not None
            else None
        )
        return SourceItem(
            source_item_id=EntityId(identity_model.source_item_id),
            identity=identity,
            provenance=provenance,
            content_fingerprint=version_model.content_fingerprint,
            retrieved_at=version_model.retrieved_at,
            version=version_model.version,
            title=version_model.title,
            snippet=version_model.snippet,
            normalized_text=version_model.normalized_text,
            author_label=version_model.author_label,
            raw_content_ref=version_model.raw_content_ref,
            content_type=version_model.content_type,
            language=language,
            published_at=_temporal_value(
                version_model.published_at_date,
                version_model.published_at_instant,
                field="published_at",
            ),
            source_updated_at=_temporal_value(
                version_model.source_updated_at_date,
                version_model.source_updated_at_instant,
                field="source_updated_at",
            ),
            completeness=_completeness_from_json(version_model.completeness),
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError("Stored source item cannot be reconstructed.") from error


def _classification_to_json(
    value: OpportunityClassification | None,
) -> dict[str, object] | None:
    if value is None:
        return None
    return {
        "classifier_version": value.classifier_version,
        "opportunity_type": value.opportunity_type,
        "target_audience": value.target_audience,
        "audience_segments": list(value.audience_segments),
        "student_relevance": value.student_relevance,
        "student_relevance_score": value.student_relevance_score,
        "international_individual_eligibility": value.international_individual_eligibility,
        "international_organization_eligibility": value.international_organization_eligibility,
        "foreign_components_allowed": value.foreign_components_allowed,
        "funding_coverage": value.funding_coverage,
        "confidence": value.confidence,
        "evidence": [
            {
                "field": item.field,
                "explanation": item.explanation,
                "source_item_id": str(item.source_item_id) if item.source_item_id else None,
                "source_item_version": item.source_item_version,
                "assertion_ids": [str(identifier) for identifier in item.assertion_ids],
                "evidence_ids": [str(identifier) for identifier in item.evidence_ids],
            }
            for item in value.evidence
        ],
    }


def _classification_from_json(value: object) -> OpportunityClassification | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise PersistenceMappingError("Stored opportunity classification must be a JSON object.")
    payload = cast(dict[str, object], value)
    expected_fields = {
        "classifier_version",
        "opportunity_type",
        "target_audience",
        "audience_segments",
        "student_relevance",
        "student_relevance_score",
        "international_individual_eligibility",
        "international_organization_eligibility",
        "foreign_components_allowed",
        "funding_coverage",
        "confidence",
        "evidence",
    }
    if set(payload) != expected_fields:
        raise PersistenceMappingError("Stored opportunity classification has an invalid field set.")
    text_fields = (
        "classifier_version",
        "opportunity_type",
        "target_audience",
        "student_relevance",
        "international_individual_eligibility",
        "international_organization_eligibility",
        "funding_coverage",
        "confidence",
    )
    if not all(isinstance(payload.get(field), str) for field in text_fields):
        raise PersistenceMappingError("Stored opportunity classification has invalid text fields.")
    audience_segments = payload.get("audience_segments")
    evidence = payload.get("evidence")
    score = payload.get("student_relevance_score")
    foreign_components_allowed = payload.get("foreign_components_allowed")
    if (
        not isinstance(audience_segments, list)
        or not all(isinstance(item, str) for item in cast(list[object], audience_segments))
        or (score is not None and (type(score) is not int or not 0 <= score <= 100))
        or (foreign_components_allowed is not None and type(foreign_components_allowed) is not bool)
        or not isinstance(evidence, list)
    ):
        raise PersistenceMappingError("Stored opportunity classification has invalid typed fields.")
    typed_audience_segments = tuple(
        cast(str, item) for item in cast(list[object], audience_segments)
    )
    typed_evidence: list[ClassificationEvidence] = []
    for raw_item in cast(list[object], evidence):
        if not isinstance(raw_item, dict):
            raise PersistenceMappingError("Stored opportunity classification evidence is invalid.")
        item = cast(dict[str, object], raw_item)
        field = item.get("field")
        explanation = item.get("explanation")
        legacy_fields = {"field", "explanation"}
        provenance_fields = {
            "field",
            "explanation",
            "source_item_id",
            "source_item_version",
            "assertion_ids",
            "evidence_ids",
        }
        if (
            frozenset(item) not in {frozenset(legacy_fields), frozenset(provenance_fields)}
            or not isinstance(field, str)
            or not isinstance(explanation, str)
        ):
            raise PersistenceMappingError("Stored opportunity classification evidence is invalid.")
        source_item_id: EntityId | None = None
        source_item_version: int | None = None
        assertion_ids: tuple[EntityId, ...] = ()
        evidence_ids: tuple[EntityId, ...] = ()
        if set(item) == provenance_fields:
            raw_source_id = item.get("source_item_id")
            raw_source_version = item.get("source_item_version")
            raw_assertion_ids = item.get("assertion_ids")
            raw_evidence_ids = item.get("evidence_ids")
            assertion_id_items = (
                cast(list[object], raw_assertion_ids) if isinstance(raw_assertion_ids, list) else []
            )
            evidence_id_items = (
                cast(list[object], raw_evidence_ids) if isinstance(raw_evidence_ids, list) else []
            )
            if (
                (raw_source_id is not None and not isinstance(raw_source_id, str))
                or (raw_source_version is not None and type(raw_source_version) is not int)
                or not isinstance(raw_assertion_ids, list)
                or not all(isinstance(identifier, str) for identifier in assertion_id_items)
                or not isinstance(raw_evidence_ids, list)
                or not all(isinstance(identifier, str) for identifier in evidence_id_items)
            ):
                raise PersistenceMappingError(
                    "Stored opportunity classification evidence provenance is invalid."
                )
            try:
                source_item_id = (
                    EntityId(UUID(raw_source_id)) if raw_source_id is not None else None
                )
                source_item_version = raw_source_version
                assertion_ids = tuple(
                    EntityId(UUID(cast(str, identifier))) for identifier in assertion_id_items
                )
                evidence_ids = tuple(
                    EntityId(UUID(cast(str, identifier))) for identifier in evidence_id_items
                )
            except ValueError as error:
                raise PersistenceMappingError(
                    "Stored opportunity classification evidence identifiers are invalid."
                ) from error
        try:
            typed_evidence.append(
                ClassificationEvidence(
                    field=field,
                    explanation=explanation,
                    source_item_id=source_item_id,
                    source_item_version=source_item_version,
                    assertion_ids=assertion_ids,
                    evidence_ids=evidence_ids,
                )
            )
        except (DomainError, TypeError, ValueError) as error:
            raise PersistenceMappingError(
                "Stored opportunity classification evidence cannot be reconstructed."
            ) from error
    try:
        return OpportunityClassification(
            classifier_version=cast(str, payload["classifier_version"]),
            opportunity_type=cast(str, payload["opportunity_type"]),
            target_audience=cast(str, payload["target_audience"]),
            audience_segments=typed_audience_segments,
            student_relevance=cast(str, payload["student_relevance"]),
            student_relevance_score=score,
            international_individual_eligibility=cast(
                str, payload["international_individual_eligibility"]
            ),
            international_organization_eligibility=cast(
                str, payload["international_organization_eligibility"]
            ),
            foreign_components_allowed=foreign_components_allowed,
            funding_coverage=cast(str, payload["funding_coverage"]),
            confidence=cast(str, payload["confidence"]),
            evidence=tuple(typed_evidence),
        )
    except (TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored opportunity classification cannot be reconstructed."
        ) from error


def _opportunity_version_to_model(
    opportunity: CanonicalOpportunity,
) -> CanonicalOpportunityVersionModel:
    return CanonicalOpportunityVersionModel(
        opportunity_id=_uuid(opportunity.opportunity_id),
        version=opportunity.version.value,
        status=opportunity.status.value,
        title=opportunity.title,
        category=opportunity.category,
        organizer=opportunity.organizer,
        description=opportunity.description,
        application_deadline=opportunity.application_deadline,
        application_url=opportunity.application_url,
        status_evidence_reference=opportunity.status_evidence_reference,
        classification=_classification_to_json(opportunity.classification),
        updated_at=opportunity.updated_at,
    )


def canonical_opportunity_from_models(
    aggregate: CanonicalOpportunityModel,
    version: CanonicalOpportunityVersionModel,
    source_item_ids: tuple[UUID, ...],
) -> CanonicalOpportunity:
    """Reconstruct one canonical snapshot and only the source links active at its version."""
    if aggregate.opportunity_id != version.opportunity_id:
        raise PersistenceMappingError("Opportunity aggregate and version rows do not match.")
    if aggregate.current_version < version.version:
        raise PersistenceMappingError("Opportunity current version cannot precede its history.")
    if aggregate.current_version == version.version and aggregate.current_status != version.status:
        raise PersistenceMappingError(
            "Opportunity aggregate status does not match its current version snapshot."
        )
    try:
        return CanonicalOpportunity(
            opportunity_id=EntityId(aggregate.opportunity_id),
            title=version.title,
            category=version.category,
            source_item_ids=frozenset(EntityId(item_id) for item_id in source_item_ids),
            created_at=aggregate.created_at,
            updated_at=version.updated_at,
            status=OpportunityStatus(version.status),
            version=OpportunityVersion(version.version),
            organizer=version.organizer,
            description=version.description,
            application_deadline=version.application_deadline,
            application_url=version.application_url,
            status_evidence_reference=version.status_evidence_reference,
            classification=_classification_from_json(version.classification),
        )
    except (DomainError, TypeError, ValueError) as error:
        raise PersistenceMappingError(
            "Stored canonical opportunity cannot be reconstructed."
        ) from error


class SqlAlchemySourceItemRepository:
    """Identity-safe repository with immutable version rows and a current-version pointer."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _lock_identity(self, identity: SourceIdentity) -> None:
        """Serialize identity lookups across mixed external-id/URL fallback cases."""
        prefix = f"source-item-identity:{_uuid(identity.source_id).hex}:"
        lock_keys: list[str] = []
        if identity.external_item_id is not None:
            lock_keys.append(f"{prefix}external:{identity.external_item_id}")
        if identity.canonical_url is not None:
            lock_keys.append(f"{prefix}url:{identity.canonical_url}")
        for lock_key in sorted(lock_keys):
            await self._session.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
                {"lock_key": lock_key},
            )

    def _identity_predicate(self, identity: SourceIdentity):
        if identity.external_item_id is not None:
            predicates = [SourceItemModel.external_item_id == identity.external_item_id]
            if identity.canonical_url is not None:
                predicates.append(
                    and_(
                        SourceItemModel.external_item_id.is_(None),
                        SourceItemModel.canonical_url == identity.canonical_url,
                    )
                )
            return or_(*predicates)
        return SourceItemModel.canonical_url == identity.canonical_url

    async def _matching_identity_models(
        self,
        identity: SourceIdentity,
    ) -> tuple[SourceItemModel, ...]:
        statement = select(SourceItemModel).where(
            SourceItemModel.source_id == _uuid(identity.source_id),
            self._identity_predicate(identity),
        )
        result = await self._session.execute(statement)
        return tuple(result.scalars().all())

    async def find_matching_identity(self, identity: SourceIdentity) -> SourceItem | None:
        """Find a matching publication using the domain's source-scoped identity rules."""
        await self._lock_identity(identity)
        matches = await self._matching_identity_models(identity)
        if len(matches) > 1:
            raise SourceItemIdentityAmbiguity()
        if not matches:
            return None
        return await self.get_current(EntityId(matches[0].source_item_id))

    async def get_current(
        self, source_item_id: EntityId, *, for_update: bool = False
    ) -> SourceItem | None:
        statement = (
            select(SourceItemModel, SourceItemVersionModel)
            .join(
                SourceItemVersionModel,
                and_(
                    SourceItemVersionModel.source_item_id == SourceItemModel.source_item_id,
                    SourceItemVersionModel.version == SourceItemModel.current_version,
                ),
            )
            .where(SourceItemModel.source_item_id == _uuid(source_item_id))
        )
        if for_update:
            statement = statement.with_for_update(of=SourceItemModel)
        result = await self._session.execute(statement)
        row = result.one_or_none()
        return source_item_from_models(*row) if row is not None else None

    async def list_current_by_source(
        self,
        source_id: EntityId,
        *,
        limit: int,
        offset: int,
        search: str | None = None,
    ) -> tuple[SourceItem, ...]:
        """List current source snapshots with stable ordering and bounded pagination."""
        statement = (
            select(SourceItemModel, SourceItemVersionModel)
            .join(
                SourceItemVersionModel,
                and_(
                    SourceItemVersionModel.source_item_id == SourceItemModel.source_item_id,
                    SourceItemVersionModel.version == SourceItemModel.current_version,
                ),
            )
            .where(SourceItemModel.source_id == _uuid(source_id))
        )
        if search is not None:
            pattern = f"%{search}%"
            statement = statement.where(
                or_(
                    SourceItemVersionModel.title.ilike(pattern),
                    SourceItemVersionModel.snippet.ilike(pattern),
                    SourceItemVersionModel.author_label.ilike(pattern),
                )
            )
        statement = (
            statement.order_by(
                SourceItemVersionModel.retrieved_at.desc(),
                SourceItemModel.source_item_id.asc(),
            )
            .offset(offset)
            .limit(limit)
        )
        result = await self._session.execute(statement)
        return tuple(source_item_from_models(*row) for row in result.all())

    async def list_current_by_sources(
        self,
        source_ids: tuple[EntityId, ...],
        *,
        limit: int,
        offset: int,
        search: str | None = None,
    ) -> tuple[SourceItem, ...]:
        """List one stable, globally paginated current-version page across sources."""
        normalized_ids = tuple(dict.fromkeys(source_ids))
        if not normalized_ids:
            return ()
        statement = (
            select(SourceItemModel, SourceItemVersionModel)
            .join(
                SourceItemVersionModel,
                and_(
                    SourceItemVersionModel.source_item_id == SourceItemModel.source_item_id,
                    SourceItemVersionModel.version == SourceItemModel.current_version,
                ),
            )
            .where(
                SourceItemModel.source_id.in_([_uuid(source_id) for source_id in normalized_ids])
            )
        )
        inactive_jobicy_status = exists(
            select(1).where(
                JobicyListingStatusModel.source_id == SourceItemModel.source_id,
                JobicyListingStatusModel.external_job_id == SourceItemModel.external_item_id,
                JobicyListingStatusModel.status.in_(("closed", "unknown")),
            )
        )
        statement = statement.where(
            ~and_(
                SourceItemVersionModel.connector_id == "jobicy-public-jobs-api-v1",
                inactive_jobicy_status,
            )
        )
        inactive_himalayas_status = exists(
            select(1).where(
                HimalayasListingStatusModel.source_id == SourceItemModel.source_id,
                HimalayasListingStatusModel.external_job_id == SourceItemModel.external_item_id,
                HimalayasListingStatusModel.status == "closed",
            )
        )
        statement = statement.where(
            ~and_(
                SourceItemVersionModel.connector_id == "himalayas-remote-jobs-public-api-v1",
                inactive_himalayas_status,
            )
        )
        himalayas_expiry_text = case(
            (
                SourceItemVersionModel.connector_id == "himalayas-remote-jobs-public-api-v1",
                sql_cast(SourceItemVersionModel.snippet, JSONB).op("->>")("scheduled_expiry"),
            ),
            else_=None,
        )
        himalayas_expiry_at = sql_cast(himalayas_expiry_text, DateTime(timezone=True))
        statement = statement.where(
            ~and_(
                SourceItemVersionModel.connector_id == "himalayas-remote-jobs-public-api-v1",
                himalayas_expiry_at.is_not(None),
                himalayas_expiry_at <= func.now(),
            )
        )
        if search is not None:
            pattern = f"%{search}%"
            statement = statement.where(
                or_(
                    SourceItemVersionModel.title.ilike(pattern),
                    SourceItemVersionModel.snippet.ilike(pattern),
                    SourceItemVersionModel.author_label.ilike(pattern),
                )
            )
        statement = (
            statement.order_by(
                SourceItemVersionModel.retrieved_at.desc(),
                SourceItemModel.source_id.asc(),
                SourceItemModel.source_item_id.asc(),
            )
            .offset(offset)
            .limit(limit)
        )
        result = await self._session.execute(statement)
        return tuple(source_item_from_models(*row) for row in result.all())

    async def get_version(
        self,
        source_item_id: EntityId,
        version: int,
    ) -> SourceItem | None:
        statement = (
            select(SourceItemModel, SourceItemVersionModel)
            .join(
                SourceItemVersionModel,
                SourceItemVersionModel.source_item_id == SourceItemModel.source_item_id,
            )
            .where(
                SourceItemModel.source_item_id == _uuid(source_item_id),
                SourceItemVersionModel.version == version,
            )
        )
        result = await self._session.execute(statement)
        row = result.one_or_none()
        return source_item_from_models(*row) if row is not None else None

    async def get_versions(
        self,
        references: tuple[tuple[EntityId, int], ...],
    ) -> tuple[SourceItem, ...]:
        """Load a batch of exact immutable publication versions with no N+1 reads."""
        requested = tuple(dict.fromkeys(references))
        if not requested:
            return ()
        if any(type(version) is not int or version < 1 for _, version in requested):
            raise PersistenceMappingError("Source-item version references must be positive.")
        predicate = or_(
            *(
                and_(
                    SourceItemVersionModel.source_item_id == _uuid(source_item_id),
                    SourceItemVersionModel.version == version,
                )
                for source_item_id, version in requested
            )
        )
        result = await self._session.execute(
            select(SourceItemModel, SourceItemVersionModel)
            .join(
                SourceItemVersionModel,
                SourceItemVersionModel.source_item_id == SourceItemModel.source_item_id,
            )
            .where(predicate)
        )
        items = {
            (item.source_item_id, item.version): item
            for item in (source_item_from_models(*row) for row in result.all())
        }
        missing = tuple(reference for reference in requested if reference not in items)
        if missing:
            raise PersistenceMappingError(
                "A historical evaluation references a missing source-item version."
            )
        return tuple(items[reference] for reference in requested)

    async def add_initial(self, item: SourceItem) -> None:
        """Create a stable publication identity and its first content snapshot."""
        if item.version != 1:
            raise InvariantViolation(
                "SOURCE_ITEM_INITIAL_VERSION_INVALID",
                "A new source item must begin at version one.",
            )
        await self._lock_identity(item.identity)
        matches = await self._matching_identity_models(item.identity)
        if matches:
            if len(matches) > 1:
                raise SourceItemIdentityAmbiguity()
            raise SourceItemIdentityConflict()

        self._session.add(
            SourceItemModel(
                source_item_id=_uuid(item.source_item_id),
                source_id=_uuid(item.identity.source_id),
                external_item_id=item.identity.external_item_id,
                canonical_url=item.identity.canonical_url,
                current_version=1,
                created_at=item.retrieved_at,
            )
        )
        await self._session.flush()
        self._session.add(_source_version_to_model(item))
        await self._session.flush()

    async def add_revision(
        self,
        item: SourceItem,
        *,
        expected_previous_version: int,
    ) -> None:
        """Append a changed content snapshot only when its expected version is current."""
        statement = (
            select(SourceItemModel)
            .where(SourceItemModel.source_item_id == _uuid(item.source_item_id))
            .with_for_update()
        )
        result = await self._session.execute(statement)
        aggregate = result.scalar_one_or_none()
        if aggregate is None:
            raise PersistenceResourceNotFound("SourceItem", str(item.source_item_id))
        if aggregate.current_version != expected_previous_version:
            raise PersistenceConcurrencyConflict(
                "The current source item version changed before the revision was persisted."
            )
        if item.version != aggregate.current_version + 1:
            raise InvariantViolation(
                "SOURCE_ITEM_REVISION_NUMBER_MISMATCH",
                "A source item revision must increment the current version by exactly one.",
            )
        if (
            aggregate.source_id != _uuid(item.identity.source_id)
            or aggregate.external_item_id != item.identity.external_item_id
            or aggregate.canonical_url != item.identity.canonical_url
        ):
            raise InvariantViolation(
                "SOURCE_ITEM_IDENTITY_CHANGED",
                "A source item revision must preserve its original source-scoped identity.",
            )

        previous_result = await self._session.execute(
            select(SourceItemVersionModel).where(
                SourceItemVersionModel.source_item_id == _uuid(item.source_item_id),
                SourceItemVersionModel.version == expected_previous_version,
            )
        )
        previous_version = previous_result.scalar_one_or_none()
        if previous_version is None:
            raise PersistenceMappingError(
                "The current SourceItem pointer refers to a missing immutable version row."
            )
        if previous_version.content_fingerprint is None:
            raise InvariantViolation(
                "SOURCE_ITEM_FINGERPRINT_MISSING",
                "A source item without a prior fingerprint cannot be version-compared safely.",
            )
        if item.content_fingerprint is None or (
            item.content_fingerprint == previous_version.content_fingerprint
        ):
            raise InvariantViolation(
                "SOURCE_ITEM_FINGERPRINT_UNCHANGED",
                "A new source item version requires a changed content fingerprint.",
            )

        aggregate.current_version = item.version
        await self._session.flush()
        self._session.add(_source_version_to_model(item))
        await self._session.flush()


class SqlAlchemyCanonicalOpportunityRepository:
    """Repository for current canonical aggregates and immutable version snapshots."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _source_links(
        self,
        opportunity_id: EntityId,
        version: int,
    ) -> tuple[UUID, ...]:
        statement = (
            select(CanonicalOpportunitySourceLinkModel.source_item_id)
            .where(
                CanonicalOpportunitySourceLinkModel.opportunity_id == _uuid(opportunity_id),
                CanonicalOpportunitySourceLinkModel.attached_in_version <= version,
            )
            .distinct()
            .order_by(CanonicalOpportunitySourceLinkModel.source_item_id)
        )
        result = await self._session.execute(statement)
        return tuple(result.scalars().all())

    async def _current_source_item_versions(
        self,
        source_item_ids: frozenset[EntityId],
    ) -> dict[UUID, int]:
        """Resolve the exact current SourceItem versions for one opportunity snapshot."""
        if not source_item_ids:
            return {}
        identifiers = tuple(_uuid(value) for value in source_item_ids)
        statement = (
            select(
                SourceItemModel.source_item_id,
                SourceItemModel.current_version,
            )
            .where(SourceItemModel.source_item_id.in_(identifiers))
            .order_by(SourceItemModel.source_item_id)
            .with_for_update()
        )
        result = await self._session.execute(statement)
        versions = {source_id: version for source_id, version in result.all()}
        missing = set(identifiers) - versions.keys()
        if missing:
            missing_id = min(missing, key=lambda value: value.int)
            raise PersistenceResourceNotFound("SourceItem", str(missing_id))
        return versions

    async def get_current(
        self, opportunity_id: EntityId, *, for_update: bool = False
    ) -> CanonicalOpportunity | None:
        statement = (
            select(CanonicalOpportunityModel, CanonicalOpportunityVersionModel)
            .join(
                CanonicalOpportunityVersionModel,
                and_(
                    CanonicalOpportunityVersionModel.opportunity_id
                    == CanonicalOpportunityModel.opportunity_id,
                    CanonicalOpportunityVersionModel.version
                    == CanonicalOpportunityModel.current_version,
                ),
            )
            .where(CanonicalOpportunityModel.opportunity_id == _uuid(opportunity_id))
        )
        if for_update:
            statement = statement.with_for_update(of=CanonicalOpportunityModel)
        result = await self._session.execute(statement)
        row = result.one_or_none()
        if row is None:
            return None
        aggregate, version = row
        source_item_ids = await self._source_links(
            EntityId(aggregate.opportunity_id),
            version.version,
        )
        return canonical_opportunity_from_models(aggregate, version, source_item_ids)

    async def get_version(
        self,
        opportunity_id: EntityId,
        version: int,
    ) -> CanonicalOpportunity | None:
        """Return one immutable canonical snapshot with the links attached by that version."""
        if type(version) is not int or version < 1:
            raise ValueError("Canonical opportunity version must be a positive integer.")
        statement = (
            select(CanonicalOpportunityModel, CanonicalOpportunityVersionModel)
            .join(
                CanonicalOpportunityVersionModel,
                CanonicalOpportunityVersionModel.opportunity_id
                == CanonicalOpportunityModel.opportunity_id,
            )
            .where(
                CanonicalOpportunityModel.opportunity_id == _uuid(opportunity_id),
                CanonicalOpportunityVersionModel.version == version,
            )
        )
        result = await self._session.execute(statement)
        row = result.one_or_none()
        if row is None:
            return None
        aggregate, snapshot = row
        source_item_ids = await self._source_links(
            EntityId(aggregate.opportunity_id),
            snapshot.version,
        )
        return canonical_opportunity_from_models(aggregate, snapshot, source_item_ids)

    async def list_current_for_source_item(
        self,
        source_item_id: EntityId,
    ) -> tuple[CanonicalOpportunity, ...]:
        """Return all current opportunity snapshots linked to one source publication.

        The EXISTS predicate selects aggregates containing the requested source item.
        The outer join loads every source link at each aggregate's current version,
        so each returned object has complete current provenance without an N+1 query.
        """
        matching_source_link = exists(
            select(1)
            .where(
                CanonicalOpportunitySourceLinkModel.opportunity_id
                == CanonicalOpportunityModel.opportunity_id,
                CanonicalOpportunitySourceLinkModel.attached_in_version
                == CanonicalOpportunityModel.current_version,
                CanonicalOpportunitySourceLinkModel.source_item_id == _uuid(source_item_id),
            )
            .correlate(CanonicalOpportunityModel)
        )
        statement = (
            select(
                CanonicalOpportunityModel,
                CanonicalOpportunityVersionModel,
                CanonicalOpportunitySourceLinkModel.source_item_id,
            )
            .join(
                CanonicalOpportunityVersionModel,
                and_(
                    CanonicalOpportunityVersionModel.opportunity_id
                    == CanonicalOpportunityModel.opportunity_id,
                    CanonicalOpportunityVersionModel.version
                    == CanonicalOpportunityModel.current_version,
                ),
            )
            .join(
                CanonicalOpportunitySourceLinkModel,
                and_(
                    CanonicalOpportunitySourceLinkModel.opportunity_id
                    == CanonicalOpportunityModel.opportunity_id,
                    CanonicalOpportunitySourceLinkModel.attached_in_version
                    == CanonicalOpportunityModel.current_version,
                ),
            )
            .where(matching_source_link)
            .order_by(
                CanonicalOpportunityModel.opportunity_id,
                CanonicalOpportunitySourceLinkModel.source_item_id,
            )
        )
        result = await self._session.execute(statement)
        grouped: dict[
            UUID,
            tuple[CanonicalOpportunityModel, CanonicalOpportunityVersionModel, list[UUID]],
        ] = {}
        for aggregate, version, linked_source_item_id in result.all():
            group = grouped.get(aggregate.opportunity_id)
            if group is None:
                grouped[aggregate.opportunity_id] = (
                    aggregate,
                    version,
                    [linked_source_item_id],
                )
            else:
                group[2].append(linked_source_item_id)
        return tuple(
            canonical_opportunity_from_models(aggregate, version, tuple(source_ids))
            for _, (aggregate, version, source_ids) in sorted(grouped.items())
        )

    async def get_linked_source_item_version(
        self,
        opportunity_id: EntityId,
        source_item_id: EntityId,
        *,
        opportunity_version: int | None = None,
    ) -> int | None:
        """Resolve the source-item version captured by one canonical snapshot."""
        statement = select(CanonicalOpportunitySourceLinkModel.source_item_version).where(
            CanonicalOpportunitySourceLinkModel.opportunity_id == _uuid(opportunity_id),
            CanonicalOpportunitySourceLinkModel.source_item_id == _uuid(source_item_id),
        )
        if opportunity_version is None:
            statement = statement.join(
                CanonicalOpportunityModel,
                and_(
                    CanonicalOpportunityModel.opportunity_id
                    == CanonicalOpportunitySourceLinkModel.opportunity_id,
                    CanonicalOpportunityModel.current_version
                    == CanonicalOpportunitySourceLinkModel.attached_in_version,
                ),
            )
        else:
            if type(opportunity_version) is not int or opportunity_version < 1:
                raise ValueError("Canonical opportunity version must be a positive integer.")
            statement = statement.where(
                CanonicalOpportunitySourceLinkModel.attached_in_version == opportunity_version
            )
        result = await self._session.execute(statement.limit(1))
        return result.scalar_one_or_none()

    async def add_initial(self, opportunity: CanonicalOpportunity) -> None:
        """Persist a new candidate aggregate, version one, and its required source links."""
        if opportunity.version.value != 1:
            raise InvariantViolation(
                "OPPORTUNITY_INITIAL_VERSION_INVALID",
                "A new canonical opportunity must begin at version one.",
            )
        source_versions = await self._current_source_item_versions(opportunity.source_item_ids)
        self._session.add(
            CanonicalOpportunityModel(
                opportunity_id=_uuid(opportunity.opportunity_id),
                current_version=1,
                current_status=opportunity.status.value,
                created_at=opportunity.created_at,
            )
        )
        await self._session.flush()
        self._session.add(_opportunity_version_to_model(opportunity))
        # The source-link rows have an immediate FK to this exact version.
        # Flush the version before adding links; SQLAlchemy has no ORM
        # relationship dependency to infer this insert ordering for us.
        await self._session.flush()
        self._session.add_all(
            [
                CanonicalOpportunitySourceLinkModel(
                    opportunity_id=_uuid(opportunity.opportunity_id),
                    source_item_id=_uuid(source_item_id),
                    attached_in_version=1,
                    source_item_version=source_versions[_uuid(source_item_id)],
                    attached_at=opportunity.created_at,
                )
                for source_item_id in sorted(opportunity.source_item_ids, key=str)
            ]
        )
        await self._session.flush()

    async def add_revision(
        self,
        opportunity: CanonicalOpportunity,
        *,
        expected_previous_version: int,
    ) -> None:
        """Append a version and new source links with an aggregate row lock."""
        statement = (
            select(CanonicalOpportunityModel)
            .where(CanonicalOpportunityModel.opportunity_id == _uuid(opportunity.opportunity_id))
            .with_for_update()
        )
        result = await self._session.execute(statement)
        aggregate = result.scalar_one_or_none()
        if aggregate is None:
            raise PersistenceResourceNotFound(
                "CanonicalOpportunity",
                str(opportunity.opportunity_id),
            )
        if aggregate.current_version != expected_previous_version:
            raise PersistenceConcurrencyConflict(
                "The current canonical opportunity version changed before the revision "
                "was persisted."
            )
        if opportunity.version.value != aggregate.current_version + 1:
            raise InvariantViolation(
                "OPPORTUNITY_REVISION_NUMBER_MISMATCH",
                "A canonical opportunity revision must increment the current version "
                "by exactly one.",
            )
        if aggregate.created_at != opportunity.created_at:
            raise InvariantViolation(
                "OPPORTUNITY_CREATION_TIMESTAMP_CHANGED",
                "A canonical opportunity revision must preserve its creation timestamp.",
            )

        current_source_ids = frozenset(
            EntityId(identifier)
            for identifier in await self._source_links(
                EntityId(aggregate.opportunity_id),
                aggregate.current_version,
            )
        )
        if not current_source_ids.issubset(opportunity.source_item_ids):
            raise InvariantViolation(
                "OPPORTUNITY_SOURCE_LINK_REMOVED",
                "Canonical opportunity revisions cannot silently remove source item history.",
            )
        source_versions = await self._current_source_item_versions(opportunity.source_item_ids)

        aggregate.current_version = opportunity.version.value
        aggregate.current_status = opportunity.status.value
        await self._session.flush()
        self._session.add(_opportunity_version_to_model(opportunity))
        # Link rows reference the newly inserted version through an immediate FK.
        await self._session.flush()
        self._session.add_all(
            [
                CanonicalOpportunitySourceLinkModel(
                    opportunity_id=_uuid(opportunity.opportunity_id),
                    source_item_id=_uuid(source_item_id),
                    attached_in_version=opportunity.version.value,
                    source_item_version=source_versions[_uuid(source_item_id)],
                    attached_at=opportunity.updated_at,
                )
                for source_item_id in sorted(opportunity.source_item_ids, key=str)
            ]
        )
        await self._session.flush()
