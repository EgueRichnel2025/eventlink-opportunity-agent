"""Govern and persist deterministic assertions extracted from a source publication."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands.evaluate_source_usage import (
    EvaluateSourceUsageCommand,
)
from opportunity_agent.application.contracts.commands.extract_source_item_assertions import (
    ExtractSourceItemAssertionsCommand,
)
from opportunity_agent.application.contracts.results.source_assertion_extraction_results import (
    ExtractSourceItemAssertionsResult,
)
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.ports.extractors.source_item_assertion_extractor import (
    SourceItemAssertionExtractor,
)
from opportunity_agent.application.ports.transactions.source_assertion_unit_of_work import (
    SourceAssertionUnitOfWork,
)
from opportunity_agent.application.use_cases.source_governance.evaluate_source_usage import (
    EvaluateSourceUsage,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceOperation,
)


class ExtractSourceItemAssertions:
    """Require ANALYZE_CONTENT permission before extraction and durable persistence."""

    def __init__(
        self,
        extractor: SourceItemAssertionExtractor,
        evaluate_source_usage: EvaluateSourceUsage,
        unit_of_work: SourceAssertionUnitOfWork,
    ) -> None:
        self._extractor = extractor
        self._evaluate_source_usage = evaluate_source_usage
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: ExtractSourceItemAssertionsCommand,
    ) -> ExtractSourceItemAssertionsResult:
        """Preflight source governance, extract outside transactions, then persist once."""
        source_item = command.source_item
        at = command.extracted_at or datetime.now(UTC)
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("Assertion extraction timestamp must be timezone-aware.")

        decision = await self._evaluate_source_usage.execute(
            EvaluateSourceUsageCommand(
                source_id=source_item.identity.source_id,
                access_method=command.access_method,
                operation=SourceOperation.ANALYZE_CONTENT,
                content_type=command.content_type,
                purpose=command.purpose,
            )
        )
        if not decision.decision.allowed:
            assert decision.decision.denial_reason is not None
            raise SourceUsageDenied(
                str(source_item.identity.source_id),
                decision.decision.denial_reason,
            )

        assessments = self._extractor.extract(source_item, extracted_at=at)
        async with self._unit_of_work as transaction:
            persisted = await transaction.source_assertions.add_assessments(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                analyzer_version=self._extractor.analyzer_version,
                prompt_version=self._extractor.prompt_version,
                schema_version=self._extractor.schema_version,
                assessed_at=at,
                assessments=assessments,
            )
            await transaction.commit()

        return ExtractSourceItemAssertionsResult(
            assessments=assessments,
            persisted=persisted,
            analyzer_version=self._extractor.analyzer_version,
            prompt_version=self._extractor.prompt_version,
            schema_version=self._extractor.schema_version,
        )
