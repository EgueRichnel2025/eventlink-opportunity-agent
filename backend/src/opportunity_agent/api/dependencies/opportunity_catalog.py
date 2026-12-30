"""Bearer authentication for private service-to-service catalog access."""

from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="OpportunityCatalogServiceBearer",
)


def matches_opportunity_catalog_service_token(
    provided_token: str,
    expected_token: str,
) -> bool:
    """Compare ASCII credentials safely; malformed Unicode credentials never escape."""
    try:
        provided = provided_token.encode("ascii")
    except UnicodeEncodeError:
        return False
    return compare_digest(provided, expected_token.encode("ascii"))


async def require_opportunity_catalog_service_token(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(_bearer_scheme),
    ],
) -> None:
    """Enforce the configured service token, remaining compatible while disabled.

    The setting is optional only for the existing loopback development integration.
    As soon as a token is configured, missing, malformed, or incorrect Bearer
    credentials are rejected before the catalog use case reads any source data.
    """
    if not hasattr(request.app.state, "opportunity_catalog_service_token"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Catalog service authentication is not initialized.",
        )

    expected = request.app.state.opportunity_catalog_service_token
    if expected is None:
        return
    if not isinstance(expected, str):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Catalog service authentication is misconfigured.",
        )

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Service authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not matches_opportunity_catalog_service_token(credentials.credentials, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Service authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )


__all__ = [
    "matches_opportunity_catalog_service_token",
    "require_opportunity_catalog_service_token",
]
