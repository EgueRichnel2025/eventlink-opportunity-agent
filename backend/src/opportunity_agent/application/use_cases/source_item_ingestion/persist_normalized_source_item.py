"""Persist a normalized source publication and its acquisition observation."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands.persist_normalized_source_item import (
    PersistNormalizedSourceItemCommand,
)
from opportunity_agent.application.contracts.results.source_item_ingestion_results import (
    PersistNormalizedSourceItemResult,
    SourceItemPersistenceDisposition,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    SourceUsagePolicy,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceOperation,
)
from opportunity_agent.domain.source_items.entities.source_item_observation import (
    SourceItemObservation,
)


class PersistNormalizedSourceItem:
    """Resolve source identity, version meaningful changes, and record every acquisition.

    The input must already have passed retrieval authorization, network access,
    content security checks, extraction, and normalization. This use case rechecks
    the current STORE_CONTENT permission before opening a short database transaction;
    it never calls a connector, parser, model, or EventLink.
    """

    def __init__(self, unit_of_work: CatalogUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: PersistNormalizedSourceItemCommand,
    ) -> PersistNormalizedSourceItemResult:
        """Create, reuse, or revise one publication and append its acquisition event."""
        candidate = command.source_item
        if candidate.version != 1:
            raise InvariantViolation(
                "INGESTION_CANDIDATE_VERSION_INVALID",
                "A normalized acquisition candidate must start at version one.",
            )

        async with self._unit_of_work as transaction:
            authorization_revision = await transaction.source_authorizations.get_current(
                candidate.identity.source_id,
                for_update=True,
            )
            decision = SourceUsagePolicy.evaluate(
                authorization_revision.authorization
                if authorization_revision is not None
                else None,
                source_id=candidate.identity.source_id,
                operational_status=None,
                method=command.access_method,
                operation=SourceOperation.STORE_CONTENT,
                content_type=candidate.content_type,
                purpose=command.purpose,
                at=datetime.now(UTC),
            )
            if not decision.allowed:
                assert decision.denial_reason is not None
                raise SourceUsageDenied(
                    str(candidate.identity.source_id),
                    decision.denial_reason,
                )
            current = await transaction.source_items.find_matching_identity(candidate.identity)
            if current is None:
                persisted = candidate
                disposition = SourceItemPersistenceDisposition.CREATED
                await transaction.source_items.add_initial(persisted)
            else:
                if candidate.content_fingerprint is None:
                    raise InvariantViolation(
                        "SOURCE_ITEM_FINGERPRINT_REQUIRED_FOR_REVISION",
                        "A known publication needs a content fingerprint to distinguish "
                        "an unchanged acquisition from a meaningful revision.",
                    )
                persisted = current.revise(
                    identity=candidate.identity,
                    provenance=candidate.provenance,
                    content_fingerprint=candidate.content_fingerprint,
                    title=candidate.title,
                    snippet=candidate.snippet,
                    normalized_text=candidate.normalized_text,
                    author_label=candidate.author_label,
                    raw_content_ref=candidate.raw_content_ref,
                    content_type=candidate.content_type,
                    language=candidate.language,
                    published_at=candidate.published_at,
                    source_updated_at=candidate.source_updated_at,
                    completeness=candidate.completeness,
                )
                if persisted is current:
                    disposition = SourceItemPersistenceDisposition.UNCHANGED
                else:
                    disposition = SourceItemPersistenceDisposition.REVISED
                    await transaction.source_items.add_revision(
                        persisted,
                        expected_previous_version=current.version,
                    )

            observation = SourceItemObservation.create(
                source_item=persisted,
                provenance=candidate.provenance,
            )
            await transaction.source_item_observations.add(observation)
            await transaction.commit()

        return PersistNormalizedSourceItemResult(
            source_item=persisted,
            observation=observation,
            disposition=disposition,
        )
