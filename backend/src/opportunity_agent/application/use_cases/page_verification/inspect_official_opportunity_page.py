"""Authorize, fetch, and persist an official-page observation without certifying it."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from urllib.parse import urlsplit

from opportunity_agent.application.contracts.commands.inspect_official_opportunity_page import (
    InspectOfficialOpportunityPageCommand,
)
from opportunity_agent.application.contracts.commands.persist_normalized_source_item import (
    PersistNormalizedSourceItemCommand,
)
from opportunity_agent.application.contracts.results import (
    inspect_official_opportunity_page_results,
)
from opportunity_agent.application.errors.application_error import SourceUsageDenied
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.application.use_cases.source_item_ingestion import (
    persist_normalized_source_item,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    SourceUsagePolicy,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
    SourceOperation,
)
from opportunity_agent.domain.source_items.entities.source_item import (
    CompletenessAssessment,
    SourceItem,
)
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
    OfficialPageSnapshot,
)

PageFetcherFactory = Callable[[tuple[str, ...]], OfficialOpportunityPageFetcher]


class InspectOfficialOpportunityPage:
    """Inspect a candidate URL only after checking the current operator authorization.

    The operator source is deliberately explicit: an RSS feed's authorization is
    never reused to authorize a third-party application or provider domain. The
    fetched HTML is persisted through the normal ingestion use case, which performs
    a second, independent STORE_CONTENT permission check.
    """

    def __init__(
        self,
        *,
        unit_of_work: CatalogUnitOfWork,
        persist_source_item: persist_normalized_source_item.PersistNormalizedSourceItem,
        fetcher_factory: PageFetcherFactory = lambda hosts: OfficialOpportunityPageFetcher(
            allowed_hosts=hosts
        ),
    ) -> None:
        self._unit_of_work = unit_of_work
        self._persist_source_item = persist_source_item
        self._fetcher_factory = fetcher_factory

    async def execute(
        self,
        command: InspectOfficialOpportunityPageCommand,
    ) -> inspect_official_opportunity_page_results.InspectOfficialOpportunityPageResult:
        """Fetch a page only when its exact host is currently approved for this source."""
        try:
            host = urlsplit(command.page_url.strip()).hostname
        except ValueError:
            host = None
        if host is None:
            # Let the same policy fail closed before any network-capable adapter is built.
            host = ""

        async with self._unit_of_work as transaction:
            revision = await transaction.source_authorizations.get_current(
                command.operator_source_id
            )
            operational_state = await transaction.source_operational_states.get_current(
                command.operator_source_id
            )
            decision = SourceUsagePolicy.evaluate(
                revision.authorization if revision is not None else None,
                source_id=command.operator_source_id,
                operational_status=(
                    operational_state.status if operational_state is not None else None
                ),
                method=SourceAccessMethod.PUBLIC_WEB_PAGE,
                operation=SourceOperation.FETCH_DETAILS,
                content_type="text/html",
                purpose=command.purpose,
                at=datetime.now(UTC),
                destination_host=host,
            )
            await transaction.commit()

        if not decision.allowed:
            assert decision.denial_reason is not None
            raise SourceUsageDenied(str(command.operator_source_id), decision.denial_reason)
        assert revision is not None
        fetcher = self._fetcher_factory(tuple(sorted(revision.authorization.approved_hosts)))
        try:
            snapshot = await fetcher.fetch(command.page_url)
        finally:
            await fetcher.aclose()

        item = self.source_item_from_snapshot(
            source_id=command.operator_source_id,
            snapshot=snapshot,
        )
        persisted = await self._persist_source_item.execute(
            PersistNormalizedSourceItemCommand(
                source_item=item,
                access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
                purpose=command.purpose,
            )
        )
        return inspect_official_opportunity_page_results.InspectOfficialOpportunityPageResult(
            snapshot=snapshot,
            persisted_item=persisted,
        )

    @staticmethod
    def source_item_from_snapshot(
        *, source_id: EntityId, snapshot: OfficialPageSnapshot
    ) -> SourceItem:
        """Represent the fetched page as a versioned evidence publication, not a claim."""
        fingerprint_payload = json.dumps(
            {
                "title": snapshot.title,
                "description": snapshot.description,
                "visible_text": snapshot.visible_text,
                "links": snapshot.links,
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        fingerprint = sha256(fingerprint_payload.encode("utf-8")).hexdigest()
        provenance = SourceProvenance(
            source_id=source_id,
            connector_id="official_opportunity_page_fetcher",
            original_url=snapshot.requested_url,
            retrieved_at=snapshot.fetched_at,
        )
        return SourceItem.create(
            identity=SourceIdentity(
                source_id=source_id,
                canonical_url=snapshot.requested_url,
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=snapshot.title,
            snippet=snapshot.description,
            normalized_text=snapshot.visible_text,
            content_type=snapshot.content_type,
            completeness=CompletenessAssessment(
                limitations=(
                    "Read-only HTML observation; page ownership and application authenticity "
                    "were not independently certified.",
                )
            ),
        )
