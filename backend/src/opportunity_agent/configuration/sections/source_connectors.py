"""Operator-owned configuration for fixed public opportunity source endpoints."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from opportunity_agent.application.ports.connectors.source_connector import SourceConnector
from opportunity_agent.connectors.static_source_connector_registry import (
    StaticSourceConnectorRegistry,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.anpe_sica_api_connector import AnpeSicaApiConnector
from opportunity_agent.integrations.edx_course_catalog_api_connector import (
    EdXCourseCatalogApiConnector,
)
from opportunity_agent.integrations.eu_funding_tenders_api_connector import (
    EUFundingTendersApiConnector,
)
from opportunity_agent.integrations.grants_gov_api_connector import GrantsGovApiConnector
from opportunity_agent.integrations.grants_watch_api_connector import GrantsWatchApiConnector
from opportunity_agent.integrations.himalayas_remote_jobs_api_connector import (
    HimalayasRemoteJobsApiConnector,
)
from opportunity_agent.integrations.jobicy_api_connector import JobicyApiConnector
from opportunity_agent.integrations.jubajobs_rss_connector import JubaJobsFeedConnector
from opportunity_agent.integrations.leboursier_catalogue_connector import (
    LeBoursierCatalogueConnector,
)
from opportunity_agent.integrations.opportunities_for_africans_feed_connector import (
    OpportunitiesForAfricansFeedConnector,
)
from opportunity_agent.integrations.remote_ok_api_connector import RemoteOkApiConnector
from opportunity_agent.integrations.rss_feed_connector import RssFeedConnector
from opportunity_agent.integrations.ted_notices_api_connector import TedNoticesApiConnector
from opportunity_agent.integrations.the_stack_jobs_api_connector import TheStackJobsApiConnector
from opportunity_agent.integrations.world_bank_procurement_api_connector import (
    WorldBankProcurementApiConnector,
)


class RssFeedSourceSettings(BaseModel):
    """One feed URL bound to an already-governed source identifier."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    feed_url: SecretStr
    content_type: str = "application/rss+xml"
    request_timeout_seconds: float = 8.0
    max_feed_bytes: int = 2 * 1024 * 1024

    @field_validator("feed_url")
    @classmethod
    def require_trusted_https_url(cls, value: SecretStr) -> SecretStr:
        """Validate endpoint security before any HTTP client is constructed."""
        RssFeedConnector.validate_feed_url(value.get_secret_value(), allow_insecure_http=False)
        return value

    @field_validator("content_type")
    @classmethod
    def normalize_supported_content_type(cls, value: str) -> str:
        """Match the exact MIME values supported by the RSS/Atom adapter."""
        normalized = value.strip().lower()
        if normalized not in {
            "application/rss+xml",
            "application/atom+xml",
            "application/xml",
            "text/xml",
        }:
            raise ValueError("Unsupported feed MIME type.")
        return normalized

    @field_validator("request_timeout_seconds")
    @classmethod
    def validate_request_timeout(cls, value: float) -> float:
        if not 0 < value <= 30:
            raise ValueError("Connector timeout must be between 0 and 30 seconds.")
        return value

    @field_validator("max_feed_bytes")
    @classmethod
    def validate_feed_size_limit(cls, value: int) -> int:
        if not 1024 <= value <= 10 * 1024 * 1024:
            raise ValueError("Feed response limit must be between 1 KiB and 10 MiB.")
        return value


class GrantsGovApiSourceSettings(BaseModel):
    """Bind the public Grants.gov API adapter to one reviewed source record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=10, ge=1, le=50)
    request_timeout_seconds: float = Field(default=12.0, gt=0, le=30)


class GrantsWatchApiSourceSettings(BaseModel):
    """Bind the free CC BY 4.0 Grants.watch registry API to an approved source."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=50, ge=1, le=100)
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=30)


class AnpeSicaApiSourceSettings(BaseModel):
    """Bind the public SIC@ partner-offer endpoint to one reviewed source record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=5, ge=1, le=10)
    request_timeout_seconds: float = Field(default=12.0, gt=0, le=30)


class EUFundingTendersApiSourceSettings(BaseModel):
    """Bind the European Commission public Search API to a reviewed source record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=25, ge=1, le=100)
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=30)


class JobicyApiSourceSettings(BaseModel):
    """Bind the public Jobicy API to one reviewed source authorization."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=25, ge=1, le=100)
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=30)


class HimalayasRemoteJobsApiSourceSettings(BaseModel):
    """Bind Himalayas public remote jobs API to the reviewed source authorization."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=20, ge=1, le=20)
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=30)
    country_code: str = Field(default="BJ", pattern=r"^[A-Z]{2}$")
    minimum_request_interval_seconds: float = Field(default=2.0, ge=0, le=10)


class EdXCourseCatalogApiSourceSettings(BaseModel):
    """Bind an edX-created catalog to approved OAuth client credentials."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    client_id: SecretStr
    client_secret: SecretStr
    catalog_id: int = Field(gt=0)
    max_results_per_discovery: int = Field(default=50, ge=1, le=100)
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=30)

    @field_validator("client_id", "client_secret")
    @classmethod
    def require_non_empty_credentials(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("edX API credentials must not be blank.")
        return value


class RemoteOkApiSourceSettings(BaseModel):
    """Bind the public Remote OK jobs API to one reviewed source authorization."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=100, ge=1, le=100)
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=30)


class LeBoursierCatalogueSourceSettings(BaseModel):
    """Bind LeBoursier's fixed public catalogue page to a reviewed source record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=25, ge=1, le=100)
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=30)


class JubaJobsFeedSourceSettings(BaseModel):
    """Bind one fixed JubaJobs partner feed to one reviewed source record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    feed_type: Literal["jobs", "tenders", "opportunities"]
    request_timeout_seconds: float = Field(default=12.0, gt=0, le=30)
    max_feed_bytes: int = Field(default=2 * 1024 * 1024, ge=1024, le=10 * 1024 * 1024)


class TedNoticesApiSourceSettings(BaseModel):
    """Bind the anonymous TED Search API to an approved source record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=100, ge=1, le=100)
    request_timeout_seconds: float = Field(default=20.0, gt=0, le=30)
    lookback_days: int = Field(default=30, ge=1, le=90)


class WorldBankProcurementApiSourceSettings(BaseModel):
    """Bind the public World Bank Procurement Notice dataset to an approved source."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=100, ge=1, le=100)
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=30)


class TheStackJobsApiSourceSettings(BaseModel):
    """Bind The Stack's free commercial-use jobs API to an approved source."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=100, ge=1, le=100)
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=30)


class OpportunitiesForAfricansSourceSettings(BaseModel):
    """Bind the public OFA RSS feed to one reviewed source authorization."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=25, ge=1, le=100)
    request_timeout_seconds: float = Field(default=12.0, gt=0, le=30)
    max_feed_bytes: int = Field(default=2 * 1024 * 1024, ge=1024, le=10 * 1024 * 1024)


class SourceConnectorSettings(BaseSettings):
    """Load the explicit adapter allowlist from SOURCE_CONNECTOR_* variables.

    RSS endpoints use SOURCE_CONNECTOR_RSS_FEEDS (JSON array); Grants.gov,
    EU Funding & Tenders, and ANPE SIC@ each use a registered-source JSON binding.
    Connector endpoints are fixed in code.
    """

    model_config = SettingsConfigDict(
        env_prefix="SOURCE_CONNECTOR_",
        extra="ignore",
    )

    rss_feeds: tuple[RssFeedSourceSettings, ...] = ()
    jubajobs_feeds: tuple[JubaJobsFeedSourceSettings, ...] = ()
    grants_gov: GrantsGovApiSourceSettings | None = None
    grants_watch: GrantsWatchApiSourceSettings | None = None
    the_stack_jobs: TheStackJobsApiSourceSettings | None = None
    world_bank_procurement: WorldBankProcurementApiSourceSettings | None = None
    ted_notices: TedNoticesApiSourceSettings | None = None
    eu_funding_tenders: EUFundingTendersApiSourceSettings | None = None
    anpe_sica: AnpeSicaApiSourceSettings | None = None
    jobicy: JobicyApiSourceSettings | None = None
    himalayas_remote_jobs: HimalayasRemoteJobsApiSourceSettings | None = None
    remote_ok: RemoteOkApiSourceSettings | None = None
    edx_course_catalog: EdXCourseCatalogApiSourceSettings | None = None
    leboursier_catalog: LeBoursierCatalogueSourceSettings | None = None
    opportunities_for_africans: OpportunitiesForAfricansSourceSettings | None = None

    @model_validator(mode="after")
    def require_unique_source_ids(self) -> SourceConnectorSettings:
        """Reject ambiguous source bindings across all configured connector types."""
        source_ids = [feed.source_id for feed in self.rss_feeds]
        if self.grants_gov is not None:
            source_ids.append(self.grants_gov.source_id)
        if self.grants_watch is not None:
            source_ids.append(self.grants_watch.source_id)
        if self.the_stack_jobs is not None:
            source_ids.append(self.the_stack_jobs.source_id)
        if self.world_bank_procurement is not None:
            source_ids.append(self.world_bank_procurement.source_id)
        if self.ted_notices is not None:
            source_ids.append(self.ted_notices.source_id)
        if self.eu_funding_tenders is not None:
            source_ids.append(self.eu_funding_tenders.source_id)
        if self.anpe_sica is not None:
            source_ids.append(self.anpe_sica.source_id)
        if self.jobicy is not None:
            source_ids.append(self.jobicy.source_id)
        if self.himalayas_remote_jobs is not None:
            source_ids.append(self.himalayas_remote_jobs.source_id)
        if self.remote_ok is not None:
            source_ids.append(self.remote_ok.source_id)
        if self.edx_course_catalog is not None:
            source_ids.append(self.edx_course_catalog.source_id)
        if self.leboursier_catalog is not None:
            source_ids.append(self.leboursier_catalog.source_id)
        if self.opportunities_for_africans is not None:
            source_ids.append(self.opportunities_for_africans.source_id)
        source_ids.extend(feed.source_id for feed in self.jubajobs_feeds)
        feed_types = [feed.feed_type for feed in self.jubajobs_feeds]
        if len(feed_types) != len(set(feed_types)):
            raise ValueError("Only one source binding is allowed for each JubaJobs feed type.")
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("A source may have only one configured connector.")
        return self

    @property
    def catalog_source_ids(self) -> tuple[UUID, ...]:
        """Return configured sources whose stored records are candidates for governed display."""
        source_ids: list[UUID] = []
        if self.grants_gov is not None:
            source_ids.append(self.grants_gov.source_id)
        if self.grants_watch is not None:
            source_ids.append(self.grants_watch.source_id)
        if self.the_stack_jobs is not None:
            source_ids.append(self.the_stack_jobs.source_id)
        if self.world_bank_procurement is not None:
            source_ids.append(self.world_bank_procurement.source_id)
        if self.ted_notices is not None:
            source_ids.append(self.ted_notices.source_id)
        if self.eu_funding_tenders is not None:
            source_ids.append(self.eu_funding_tenders.source_id)
        if self.anpe_sica is not None:
            source_ids.append(self.anpe_sica.source_id)
        if self.jobicy is not None:
            source_ids.append(self.jobicy.source_id)
        if self.himalayas_remote_jobs is not None:
            source_ids.append(self.himalayas_remote_jobs.source_id)
        if self.remote_ok is not None:
            source_ids.append(self.remote_ok.source_id)
        if self.edx_course_catalog is not None:
            source_ids.append(self.edx_course_catalog.source_id)
        if self.leboursier_catalog is not None:
            source_ids.append(self.leboursier_catalog.source_id)
        if self.opportunities_for_africans is not None:
            source_ids.append(self.opportunities_for_africans.source_id)
        source_ids.extend(feed.source_id for feed in self.jubajobs_feeds)
        return tuple(source_ids)

    def create_registry(self, *, source_id: UUID | None = None) -> StaticSourceConnectorRegistry:
        """Construct only operator-configured adapters, optionally for one source ID."""
        feeds = self.rss_feeds
        if source_id is not None:
            feeds = tuple(feed for feed in feeds if feed.source_id == source_id)

        connectors: list[SourceConnector] = [
            JubaJobsFeedConnector(
                source_id=EntityId(feed.source_id),
                feed_type=feed.feed_type,
                request_timeout_seconds=feed.request_timeout_seconds,
                max_feed_bytes=feed.max_feed_bytes,
            )
            for feed in self.jubajobs_feeds
            if source_id is None or feed.source_id == source_id
        ]
        connectors.extend(
            RssFeedConnector(
                source_id=EntityId(feed.source_id),
                feed_url=feed.feed_url.get_secret_value(),
                content_type=feed.content_type,
                request_timeout_seconds=feed.request_timeout_seconds,
                max_feed_bytes=feed.max_feed_bytes,
            )
            for feed in feeds
        )
        grants_gov = self.grants_gov
        if grants_gov is not None and (source_id is None or grants_gov.source_id == source_id):
            connectors.append(
                GrantsGovApiConnector(
                    source_id=EntityId(grants_gov.source_id),
                    max_results_per_discovery=grants_gov.max_results_per_discovery,
                    request_timeout_seconds=grants_gov.request_timeout_seconds,
                )
            )
        grants_watch = self.grants_watch
        if grants_watch is not None and (source_id is None or grants_watch.source_id == source_id):
            connectors.append(
                GrantsWatchApiConnector(
                    source_id=EntityId(grants_watch.source_id),
                    max_results_per_discovery=grants_watch.max_results_per_discovery,
                    request_timeout_seconds=grants_watch.request_timeout_seconds,
                )
            )
        the_stack = self.the_stack_jobs
        if the_stack is not None and (source_id is None or the_stack.source_id == source_id):
            connectors.append(
                TheStackJobsApiConnector(
                    source_id=EntityId(the_stack.source_id),
                    max_results_per_discovery=the_stack.max_results_per_discovery,
                    request_timeout_seconds=the_stack.request_timeout_seconds,
                )
            )
        ted_notices = self.ted_notices
        if ted_notices is not None and (source_id is None or ted_notices.source_id == source_id):
            connectors.append(
                TedNoticesApiConnector(
                    source_id=EntityId(ted_notices.source_id),
                    max_results_per_discovery=ted_notices.max_results_per_discovery,
                    request_timeout_seconds=ted_notices.request_timeout_seconds,
                    lookback_days=ted_notices.lookback_days,
                )
            )
        world_bank = self.world_bank_procurement
        if world_bank is not None and (source_id is None or world_bank.source_id == source_id):
            connectors.append(
                WorldBankProcurementApiConnector(
                    source_id=EntityId(world_bank.source_id),
                    max_results_per_discovery=world_bank.max_results_per_discovery,
                    request_timeout_seconds=world_bank.request_timeout_seconds,
                )
            )
        eu_funding_tenders = self.eu_funding_tenders
        if eu_funding_tenders is not None and (
            source_id is None or eu_funding_tenders.source_id == source_id
        ):
            connectors.append(
                EUFundingTendersApiConnector(
                    source_id=EntityId(eu_funding_tenders.source_id),
                    max_results_per_discovery=eu_funding_tenders.max_results_per_discovery,
                    request_timeout_seconds=eu_funding_tenders.request_timeout_seconds,
                )
            )
        anpe_sica = self.anpe_sica
        if anpe_sica is not None and (source_id is None or anpe_sica.source_id == source_id):
            connectors.append(
                AnpeSicaApiConnector(
                    source_id=EntityId(anpe_sica.source_id),
                    max_results_per_discovery=anpe_sica.max_results_per_discovery,
                    request_timeout_seconds=anpe_sica.request_timeout_seconds,
                )
            )
        jobicy = self.jobicy
        if jobicy is not None and (source_id is None or jobicy.source_id == source_id):
            connectors.append(
                JobicyApiConnector(
                    source_id=EntityId(jobicy.source_id),
                    max_results_per_discovery=jobicy.max_results_per_discovery,
                    request_timeout_seconds=jobicy.request_timeout_seconds,
                )
            )
        himalayas = self.himalayas_remote_jobs
        if himalayas is not None and (source_id is None or himalayas.source_id == source_id):
            connectors.append(
                HimalayasRemoteJobsApiConnector(
                    source_id=EntityId(himalayas.source_id),
                    max_results_per_discovery=himalayas.max_results_per_discovery,
                    request_timeout_seconds=himalayas.request_timeout_seconds,
                    country_code=himalayas.country_code,
                    minimum_request_interval_seconds=himalayas.minimum_request_interval_seconds,
                )
            )
        edx = self.edx_course_catalog
        if edx is not None and (source_id is None or edx.source_id == source_id):
            connectors.append(
                EdXCourseCatalogApiConnector(
                    source_id=EntityId(edx.source_id),
                    client_id=edx.client_id.get_secret_value(),
                    client_secret=edx.client_secret.get_secret_value(),
                    catalog_id=edx.catalog_id,
                    max_results_per_discovery=edx.max_results_per_discovery,
                    request_timeout_seconds=edx.request_timeout_seconds,
                )
            )
        remote_ok = self.remote_ok
        if remote_ok is not None and (source_id is None or remote_ok.source_id == source_id):
            connectors.append(
                RemoteOkApiConnector(
                    source_id=EntityId(remote_ok.source_id),
                    max_results_per_discovery=remote_ok.max_results_per_discovery,
                    request_timeout_seconds=remote_ok.request_timeout_seconds,
                )
            )
        leboursier = self.leboursier_catalog
        if leboursier is not None and (source_id is None or leboursier.source_id == source_id):
            connectors.append(
                LeBoursierCatalogueConnector(
                    source_id=EntityId(leboursier.source_id),
                    max_results_per_discovery=leboursier.max_results_per_discovery,
                    request_timeout_seconds=leboursier.request_timeout_seconds,
                )
            )
        ofa = self.opportunities_for_africans
        if ofa is not None and (source_id is None or ofa.source_id == source_id):
            connectors.append(
                OpportunitiesForAfricansFeedConnector(
                    source_id=EntityId(ofa.source_id),
                    max_results_per_discovery=ofa.max_results_per_discovery,
                    request_timeout_seconds=ofa.request_timeout_seconds,
                    max_feed_bytes=ofa.max_feed_bytes,
                )
            )
        return StaticSourceConnectorRegistry(connectors)


__all__ = [
    "AnpeSicaApiSourceSettings",
    "EdXCourseCatalogApiSourceSettings",
    "EUFundingTendersApiSourceSettings",
    "GrantsGovApiSourceSettings",
    "GrantsWatchApiSourceSettings",
    "TheStackJobsApiSourceSettings",
    "WorldBankProcurementApiSourceSettings",
    "TedNoticesApiSourceSettings",
    "JobicyApiSourceSettings",
    "JubaJobsFeedSourceSettings",
    "HimalayasRemoteJobsApiSourceSettings",
    "LeBoursierCatalogueSourceSettings",
    "OpportunitiesForAfricansSourceSettings",
    "RemoteOkApiSourceSettings",
    "RssFeedSourceSettings",
    "SourceConnectorSettings",
]
