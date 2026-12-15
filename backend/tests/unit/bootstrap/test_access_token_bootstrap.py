"""Tests for explicit, fail-closed access-token verifier installation."""

import asyncio

from fastapi import FastAPI

from opportunity_agent.bootstrap import install_access_token_verifier
from opportunity_agent.configuration import AccessTokenSettings
from opportunity_agent.integrations.security import JwksJwtAccessTokenVerifier


def test_incomplete_provider_settings_leave_verifier_uninstalled() -> None:
    app = FastAPI()

    result = install_access_token_verifier(app, AccessTokenSettings())

    assert result is None
    assert app.state.access_token_verifier is None
    assert app.router.on_shutdown == []


def test_complete_provider_settings_install_verifier_and_register_shutdown() -> None:
    app = FastAPI()
    settings = AccessTokenSettings(
        issuer="https://identity.example.test/realms/eventlink",
        audience="eventlink-opportunity-api",
        jwks_url="https://identity.example.test/realms/eventlink/protocol/openid-connect/certs",
    )

    verifier = install_access_token_verifier(app, settings)

    assert isinstance(verifier, JwksJwtAccessTokenVerifier)
    assert app.state.access_token_verifier is verifier
    assert len(app.router.on_shutdown) == 1

    assert verifier._http_client.is_closed is False
    asyncio.run(app.router.on_shutdown[0]())
    assert verifier._http_client.is_closed
