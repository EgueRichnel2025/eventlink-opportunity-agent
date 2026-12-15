"""FastAPI boundary for Bearer access-token verification."""

from typing import Annotated, cast

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    AccessTokenVerificationUnavailable,
    InvalidAccessToken,
)
from opportunity_agent.application.ports.security.access_token_verifier import (
    AccessTokenVerifier,
)

_bearer_scheme = HTTPBearer(auto_error=False)


def get_access_token_verifier(request: Request) -> AccessTokenVerifier:
    """Resolve the trusted verifier installed by the application bootstrap.

    The application deliberately has no permissive fallback. Until a concrete
    provider adapter is configured, protected requests fail with HTTP 503.
    """
    verifier = getattr(request.app.state, "access_token_verifier", None)
    if verifier is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is not configured.",
        )
    return cast(AccessTokenVerifier, verifier)


async def get_authenticated_actor(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
) -> AuthenticatedActor:
    """Require a Bearer credential and return only its verifier-produced identity."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    verifier = get_access_token_verifier(request)
    try:
        return await verifier.verify(credentials.credentials)
    except InvalidAccessToken as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="The access token is invalid or expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error
    except AccessTokenVerificationUnavailable as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable.",
        ) from error


__all__ = ["get_access_token_verifier", "get_authenticated_actor"]
