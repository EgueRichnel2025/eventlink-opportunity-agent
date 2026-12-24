"""Asynchronous JWT access-token verification using a trusted JWKS endpoint."""

import asyncio
import json
import time
from datetime import UTC, datetime
from typing import Any, cast
from urllib.parse import urlparse

import httpx
import jwt
from jwt import PyJWK, PyJWTError

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    AccessTokenVerificationUnavailable,
    InvalidAccessToken,
)
from opportunity_agent.integrations.common.http.public_network_transport import (
    PublicNetworkAsyncHTTPTransport,
    configured_egress_proxy_url,
)

_MAX_TOKEN_LENGTH = 16_384
_MAX_JWKS_BYTES = 1_048_576
_MAX_JWKS_KEYS = 100
_ALGORITHM_KEY_TYPES = {"RS256": "RSA", "ES256": "EC"}


class JwksJwtAccessTokenVerifier:
    """Verify RS256/ES256 access tokens against a configured issuer and JWKS.

    Signing keys are cached for a bounded TTL. An unknown ``kid`` triggers at most
    one refresh during the configured cooldown, allowing ordinary key rotation
    without making attacker-controlled key IDs an unbounded JWKS-fetch primitive.
    Redirects are disabled, the JWKS response is size-limited, and stale keys are
    not used after the cache expires if the trusted endpoint is unavailable. Its
    default HTTP transport pins DNS to globally routable addresses and rejects
    private/reserved answers before opening a socket.
    """

    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        jwks_url: str,
        algorithms: tuple[str, ...] = ("RS256",),
        cache_ttl_seconds: int = 300,
        unknown_kid_refresh_interval_seconds: int = 30,
        request_timeout_seconds: float = 3.0,
        leeway_seconds: int = 30,
        token_type_header: str = "typ",
        expected_token_type: str = "JWT",
        required_scopes: tuple[str, ...] = (),
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._issuer = self._validate_issuer_url(issuer)
        self._audience = self._require_nonblank(audience, "audience")
        self._jwks_url = self._validate_jwks_url(jwks_url)
        supported = {"RS256", "ES256"}
        if not algorithms or any(item not in supported for item in algorithms):
            raise ValueError("Only RS256 and ES256 may be enabled.")
        if cache_ttl_seconds < 1 or unknown_kid_refresh_interval_seconds < 1:
            raise ValueError("JWKS cache durations must be positive.")
        if not 0 < request_timeout_seconds <= 30 or not 0 <= leeway_seconds <= 120:
            raise ValueError("Invalid token-verification timeout or clock leeway.")

        self._algorithms = algorithms
        self._cache_ttl_seconds = cache_ttl_seconds
        self._unknown_kid_refresh_interval_seconds = unknown_kid_refresh_interval_seconds
        self._leeway_seconds = leeway_seconds
        self._token_type_header = self._require_nonblank(token_type_header, "token type header")
        self._expected_token_type = self._require_nonblank(
            expected_token_type, "expected token type"
        )
        normalized_scopes = tuple(dict.fromkeys(scope.strip() for scope in required_scopes))
        if any(
            not scope or any(character.isspace() for character in scope)
            for scope in normalized_scopes
        ):
            raise ValueError("Required OAuth scopes must be non-empty individual scope tokens.")
        self._required_scopes = frozenset(normalized_scopes)
        self._http_client = http_client or httpx.AsyncClient(
            transport=PublicNetworkAsyncHTTPTransport(
                proxy_url=configured_egress_proxy_url(),
                max_connections=5,
                max_keepalive_connections=2,
            ),
            timeout=httpx.Timeout(request_timeout_seconds),
            follow_redirects=False,
            trust_env=False,
        )
        self._owns_http_client = http_client is None
        self._keys: dict[tuple[str, str], PyJWK] = {}
        self._fetched_at = 0.0
        self._last_unknown_kid_refresh_at = 0.0
        self._refresh_lock = asyncio.Lock()

    async def verify(self, access_token: str) -> AuthenticatedActor:
        """Validate signature and registered claims, then return a verified actor."""
        if not access_token or len(access_token) > _MAX_TOKEN_LENGTH:
            raise InvalidAccessToken()

        try:
            header = jwt.get_unverified_header(access_token)
        except PyJWTError as error:
            raise InvalidAccessToken() from error

        algorithm = header.get("alg")
        key_id = header.get("kid")
        if (
            not isinstance(algorithm, str)
            or algorithm not in self._algorithms
            or not isinstance(key_id, str)
            or not key_id.strip()
            or len(key_id) > 256
            or any(name in header for name in ("jku", "jwk", "x5u", "crit", "b64"))
        ):
            raise InvalidAccessToken()

        signing_key = await self._get_signing_key(key_id, algorithm)
        try:
            claims = jwt.decode(
                access_token,
                signing_key.key,
                algorithms=list(self._algorithms),
                issuer=self._issuer,
                audience=self._audience,
                leeway=self._leeway_seconds,
                options={
                    "require": ["exp", "iss", "aud", "sub"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_nbf": True,
                    "verify_iat": True,
                    "verify_iss": True,
                    "verify_aud": True,
                    "enforce_minimum_key_length": True,
                },
            )
        except PyJWTError as error:
            raise InvalidAccessToken() from error

        subject = claims.get("sub")
        if (
            not isinstance(subject, str)
            or not subject.strip()
            or header.get(self._token_type_header) != self._expected_token_type
            or not self._has_required_scopes(claims)
        ):
            raise InvalidAccessToken()

        return AuthenticatedActor(
            issuer=self._issuer,
            subject=subject,
            authenticated_at=datetime.now(UTC),
            authentication_method=f"jwt-jwks:{algorithm}",
        )

    def _has_required_scopes(self, claims: dict[str, Any]) -> bool:
        """Check regular scopes and ZITADEL's project-audience scope representation.

        ZITADEL represents its reserved project audience scope by adding the
        project ID to the signed JWT aud claim. The JWT audience check already
        runs in jwt.decode; this method binds that scope to the configured aud.
        """
        if not self._required_scopes:
            return True
        granted: set[str] = set()
        scope_claim = claims.get("scope")
        if isinstance(scope_claim, str):
            granted.update(scope_claim.split())
        scp_claim = claims.get("scp")
        if isinstance(scp_claim, list):
            scp_items = cast(list[object], scp_claim)
            if all(isinstance(item, str) for item in scp_items):
                granted.update(cast(list[str], scp_items))

        audience_claim = claims.get("aud")
        audiences: set[str]
        if isinstance(audience_claim, str):
            audiences = {audience_claim}
        elif isinstance(audience_claim, list):
            audience_items = cast(list[object], audience_claim)
            if all(isinstance(item, str) for item in audience_items):
                audiences = set(cast(list[str], audience_items))
            else:
                audiences = set()
        else:
            audiences = set()

        zitadel_prefix = "urn:zitadel:iam:org:project:id:"
        zitadel_suffix = ":aud"
        for scope in self._required_scopes:
            if scope.startswith(zitadel_prefix) and scope.endswith(zitadel_suffix):
                project_id = scope[len(zitadel_prefix) : -len(zitadel_suffix)]
                if project_id != self._audience or project_id not in audiences:
                    return False
            elif scope not in granted:
                return False
        return True

    async def aclose(self) -> None:
        """Close the internally managed HTTP pool, leaving injected clients untouched."""
        if self._owns_http_client:
            await self._http_client.aclose()

    async def _get_signing_key(self, key_id: str, algorithm: str) -> PyJWK:
        cache_key = (key_id, algorithm)
        now = time.monotonic()
        async with self._refresh_lock:
            cached_key = self._keys.get(cache_key)
            cache_is_fresh = bool(self._keys) and now - self._fetched_at < self._cache_ttl_seconds
            if cached_key is not None and cache_is_fresh:
                return cached_key

            if (
                cache_is_fresh
                and cached_key is None
                and (
                    now - self._last_unknown_kid_refresh_at
                    < self._unknown_kid_refresh_interval_seconds
                )
            ):
                raise InvalidAccessToken()
            await self._refresh_keys()
            signing_key = self._keys.get(cache_key)
            if signing_key is None:
                self._last_unknown_kid_refresh_at = now
                raise InvalidAccessToken()
            return signing_key

    async def _refresh_keys(self) -> None:
        try:
            content = bytearray()
            async with self._http_client.stream("GET", self._jwks_url) as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes(chunk_size=64 * 1024):
                    content.extend(chunk)
                    if len(content) > _MAX_JWKS_BYTES:
                        raise AccessTokenVerificationUnavailable()
            payload_value: object = json.loads(content)
        except AccessTokenVerificationUnavailable:
            raise
        except (httpx.HTTPError, ValueError) as error:
            raise AccessTokenVerificationUnavailable() from error

        if not isinstance(payload_value, dict):
            raise AccessTokenVerificationUnavailable()
        payload = cast(dict[str, Any], payload_value)
        raw_keys_value = payload.get("keys")
        if not isinstance(raw_keys_value, list):
            raise AccessTokenVerificationUnavailable()
        raw_keys = cast(list[Any], raw_keys_value)
        if not raw_keys or len(raw_keys) > _MAX_JWKS_KEYS:
            raise AccessTokenVerificationUnavailable()

        parsed_keys: dict[tuple[str, str], PyJWK] = {}
        duplicate_ids: set[tuple[str, str]] = set()
        for raw_key in raw_keys:
            parsed = self._parse_jwk(raw_key)
            if parsed is None:
                continue
            key_id, algorithm, key = parsed
            cache_key = (key_id, algorithm)
            if cache_key in parsed_keys:
                duplicate_ids.add(cache_key)
            parsed_keys[cache_key] = key

        for duplicate_id in duplicate_ids:
            parsed_keys.pop(duplicate_id, None)
        if not parsed_keys:
            raise AccessTokenVerificationUnavailable()

        self._keys = parsed_keys
        self._fetched_at = time.monotonic()

    def _parse_jwk(self, raw_key: Any) -> tuple[str, str, PyJWK] | None:
        if not isinstance(raw_key, dict):
            return None
        key_data = cast(dict[str, Any], raw_key)
        key_id: object = key_data.get("kid")
        key_type: object = key_data.get("kty")
        key_algorithm: object = key_data.get("alg")
        use: object = key_data.get("use")
        key_ops: object = key_data.get("key_ops")
        if (
            not isinstance(key_id, str)
            or not key_id.strip()
            or len(key_id) > 256
            or use not in (None, "sig")
            or (key_ops is not None and (not isinstance(key_ops, list) or "verify" not in key_ops))
        ):
            return None

        candidate_algorithms = (
            (key_algorithm,) if isinstance(key_algorithm, str) else self._algorithms
        )
        for algorithm in candidate_algorithms:
            if algorithm not in self._algorithms or _ALGORITHM_KEY_TYPES[algorithm] != key_type:
                continue
            try:
                jwk = PyJWK.from_dict(key_data, algorithm=algorithm)
            except PyJWTError, TypeError, ValueError:
                continue
            if jwk.algorithm_name != algorithm or jwk.key_id != key_id:
                continue
            return key_id, algorithm, jwk
        return None

    @staticmethod
    def _require_nonblank(value: str, name: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError(f"{name} must not be blank.")
        return normalized

    @staticmethod
    def _validate_issuer_url(value: str) -> str:
        normalized = value.strip()
        parsed = urlparse(normalized)
        local_hosts = {"localhost", "127.0.0.1", "::1"}
        is_secure = parsed.scheme == "https"
        is_local_http = parsed.scheme == "http" and parsed.hostname in local_hosts
        if not (is_secure or is_local_http):
            raise ValueError("Issuer URL must use HTTPS (HTTP is allowed only for loopback hosts).")
        if (
            not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.fragment
            or parsed.query
        ):
            raise ValueError("Issuer URL must have a host and no credentials, query, or fragment.")
        return normalized

    @staticmethod
    def _validate_jwks_url(value: str) -> str:
        normalized = value.strip()
        parsed = urlparse(normalized)
        local_hosts = {"localhost", "127.0.0.1", "::1"}
        is_secure = parsed.scheme == "https"
        is_local_http = parsed.scheme == "http" and parsed.hostname in local_hosts
        if not (is_secure or is_local_http):
            raise ValueError("JWKS URL must use HTTPS (HTTP is allowed only for loopback hosts).")
        if not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
            raise ValueError("JWKS URL must have a host and no credentials or fragment.")
        return normalized


__all__ = ["JwksJwtAccessTokenVerifier"]
