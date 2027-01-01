"""External-service adapters kept outside the application and domain layers."""

from .anpe_sica_api_connector import AnpeSicaApiConnector
from .grants_gov_api_connector import (
    GRANTS_GOV_ATTRIBUTION_NOTICE,
    GrantsGovApiConnector,
)
from .himalayas_remote_jobs_api_connector import HimalayasRemoteJobsApiConnector
from .jobicy_api_connector import JobicyApiConnector
from .leboursier_catalogue_connector import LeBoursierCatalogueConnector
from .opportunities_for_africans_feed_connector import OpportunitiesForAfricansFeedConnector
from .remote_ok_api_connector import RemoteOkApiConnector
from .rss_feed_connector import RssFeedConnector

__all__ = [
    "AnpeSicaApiConnector",
    "GRANTS_GOV_ATTRIBUTION_NOTICE",
    "GrantsGovApiConnector",
    "HimalayasRemoteJobsApiConnector",
    "JobicyApiConnector",
    "LeBoursierCatalogueConnector",
    "OpportunitiesForAfricansFeedConnector",
    "RemoteOkApiConnector",
    "RssFeedConnector",
]
