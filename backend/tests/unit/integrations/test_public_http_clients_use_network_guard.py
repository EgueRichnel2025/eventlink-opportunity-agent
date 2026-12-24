"""Default outbound HTTP clients must use the public-only DNS-pinning transport."""

import pytest

from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.common.http.public_network_transport import (
    PublicNetworkAsyncHTTPTransport,
)
from opportunity_agent.integrations.grants_gov_api_connector import GrantsGovApiConnector
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
)
from opportunity_agent.integrations.rss_feed_connector import RssFeedConnector
from opportunity_agent.integrations.security.jwks_jwt_access_token_verifier import (
    JwksJwtAccessTokenVerifier,
)


def configured_transport(adapter: object, client_attribute: str) -> object:
    """Inspect the transport installed on a freshly constructed HTTPX client."""
    client = vars(adapter)[client_attribute]
    return client._transport


@pytest.mark.asyncio
async def test_all_default_outbound_clients_use_public_only_transport() -> None:
    grants = GrantsGovApiConnector(source_id=new_entity_id())
    rss = RssFeedConnector(
        source_id=new_entity_id(),
        feed_url="https://feed.example.test/opportunities.xml",
    )
    pages = OfficialOpportunityPageFetcher(allowed_hosts=("pages.example.test",))
    jwks = JwksJwtAccessTokenVerifier(
        issuer="https://identity.example.test/realms/eventlink",
        audience="eventlink-api",
        jwks_url="https://identity.example.test/realms/eventlink/protocol/openid-connect/certs",
    )

    try:
        clients = (
            (grants, "_http_client"),
            (rss, "_http_client"),
            (pages, "_client"),
            (jwks, "_http_client"),
        )
        assert all(
            isinstance(
                configured_transport(adapter, client_attribute),
                PublicNetworkAsyncHTTPTransport,
            )
            for adapter, client_attribute in clients
        )
    finally:
        await grants.aclose()
        await rss.aclose()
        await pages.aclose()
        await jwks.aclose()


@pytest.mark.asyncio
async def test_all_default_outbound_clients_use_configured_egress_proxy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EVENTLINK_EGRESS_PROXY_URL", "http://egress:3128")
    grants = GrantsGovApiConnector(source_id=new_entity_id())
    rss = RssFeedConnector(
        source_id=new_entity_id(),
        feed_url="https://feed.example.test/opportunities.xml",
    )
    pages = OfficialOpportunityPageFetcher(allowed_hosts=("pages.example.test",))
    jwks = JwksJwtAccessTokenVerifier(
        issuer="https://identity.example.test/realms/eventlink",
        audience="eventlink-api",
        jwks_url="https://identity.example.test/realms/eventlink/protocol/openid-connect/certs",
    )

    try:
        clients = (
            (grants, "_http_client"),
            (rss, "_http_client"),
            (pages, "_client"),
            (jwks, "_http_client"),
        )
        transports = tuple(
            configured_transport(adapter, client_attribute) for adapter, client_attribute in clients
        )
        assert all(
            isinstance(transport, PublicNetworkAsyncHTTPTransport) for transport in transports
        )
        assert all(vars(transport).get("_proxy_transport") is not None for transport in transports)
        assert all(vars(transport).get("_pool") is None for transport in transports)
    finally:
        await grants.aclose()
        await rss.aclose()
        await pages.aclose()
        await jwks.aclose()
