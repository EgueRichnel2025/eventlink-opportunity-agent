"""Application bootstrap for the external access-token verification adapter."""

from fastapi import FastAPI

from opportunity_agent.configuration import AccessTokenSettings
from opportunity_agent.integrations.security import JwksJwtAccessTokenVerifier


def install_access_token_verifier(
    app: FastAPI,
    settings: AccessTokenSettings,
) -> JwksJwtAccessTokenVerifier | None:
    """Install the configured JWT/JWKS verifier and close its HTTP pool on shutdown.

    An incomplete provider configuration leaves the verifier unset. The protected
    FastAPI dependency then returns HTTP 503 rather than accepting an unverified
    identity. Applications that already own a lifespan should call this during
    startup and arrange ``verifier.aclose()`` during shutdown instead.
    """
    app.state.access_token_verifier = None
    if not settings.is_configured:
        return None

    verifier = settings.create_verifier()
    app.state.access_token_verifier = verifier
    app.router.on_shutdown.append(verifier.aclose)
    return verifier


__all__ = ["install_access_token_verifier"]
