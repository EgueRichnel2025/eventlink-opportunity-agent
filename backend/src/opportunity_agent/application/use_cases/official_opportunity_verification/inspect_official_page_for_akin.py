"""Inspect a configured official provider page for Akin under source governance.

The workflow returns bounded, source-attributed fact assessments only. It never
persists the page HTML or follows redirects; Akin may retain facts only when the
provider has explicitly approved the exact STORE_CONTENT scope.
"""

from urllib.parse import urlsplit

from opportunity_agent.application.contracts.commands.evaluate_source_usage import (
    EvaluateSourceUsageCommand,
)
from opportunity_agent.application.contracts.commands.record_source_operational_status import (
    RecordSourceOperationalStatusCommand,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.ports.official_opportunity_fact_extractor import (
    OfficialOpportunityFactExtractorPort,
)
from opportunity_agent.application.ports.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcherPort,
)
from opportunity_agent.application.use_cases.source_governance import (
    EvaluateSourceUsage,
    RecordSourceOperationalStatus,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)

OFFICIAL_PROVIDER_PURPOSE = "opportunity_official_provider_verification"
_PROVIDER_CONTENT_TYPE = "text/html"


class InspectOfficialPageForAkin:
    """Inspect one allowlisted page and separately gate user-facing fact reporting."""

    def __init__(
        self,
        *,
        evaluate_source_usage: EvaluateSourceUsage,
        record_operational_status: RecordSourceOperationalStatus,
        page_fetcher: OfficialOpportunityPageFetcherPort,
        fact_extractor: OfficialOpportunityFactExtractorPort,
    ) -> None:
        self._evaluate_source_usage = evaluate_source_usage
        self._record_operational_status = record_operational_status
        self._page_fetcher = page_fetcher
        self._fact_extractor = fact_extractor

    async def execute(self, *, source_id: EntityId, page_url: str):
        requested_url = self._page_fetcher.validate_url(page_url)
        hostname = urlsplit(requested_url).hostname
        if hostname is None:
            raise InvalidValueObject("Official page URL must contain a hostname.")

        # All required permissions are evaluated before the first network request.
        for operation in (
            SourceOperation.FETCH_DETAILS,
            SourceOperation.ANALYZE_CONTENT,
            SourceOperation.STORE_CONTENT,
        ):
            decision = await self._evaluate_source_usage.execute(
                EvaluateSourceUsageCommand(
                    source_id=source_id,
                    access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
                    operation=operation,
                    content_type=_PROVIDER_CONTENT_TYPE,
                    purpose=OFFICIAL_PROVIDER_PURPOSE,
                    is_health_probe=operation is SourceOperation.FETCH_DETAILS,
                    destination_host=hostname,
                )
            )
            if not decision.decision.allowed:
                assert decision.decision.denial_reason is not None
                raise SourceUsageDenied(str(source_id), decision.decision.denial_reason)

        page = await self._page_fetcher.fetch(requested_url)
        if page.final_url != requested_url:
            raise InvalidValueObject("Official provider page changed its requested URL.")
        await self._record_operational_status.execute(
            RecordSourceOperationalStatusCommand(
                source_id=source_id,
                operational_status=OperationalStatus.ENABLED,
                observed_by="akin-official-page-inspection",
                change_reason=(
                    "The approved public detail page returned a valid HTTP 200 HTML response."
                ),
            )
        )
        assessments = self._fact_extractor.extract(page)
        reporting_decision = await self._evaluate_source_usage.execute(
            EvaluateSourceUsageCommand(
                source_id=source_id,
                access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
                operation=SourceOperation.REDISTRIBUTE_CONTENT,
                content_type=_PROVIDER_CONTENT_TYPE,
                purpose=OFFICIAL_PROVIDER_PURPOSE,
                destination_host=hostname,
            )
        )
        # Internal extraction is distinct from permission to relay facts to Akin users.
        return page, assessments, reporting_decision.decision.allowed


__all__ = ["InspectOfficialPageForAkin", "OFFICIAL_PROVIDER_PURPOSE"]
