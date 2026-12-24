"""HTTPX transport that pins DNS results to globally routable IP addresses."""

from __future__ import annotations

import ipaddress
import os
import socket
import ssl
from collections.abc import AsyncIterable, AsyncIterator, Iterable
from typing import Protocol, cast
from urllib.parse import urlsplit

import anyio
import httpcore
import httpx


class PublicOnlyAsyncNetworkBackend(httpcore.AsyncNetworkBackend):
    """Resolve once, reject every non-public answer, and connect to a pinned IP.

    TLS is still initiated by httpcore with the original URL hostname, preserving
    certificate validation and SNI while avoiding a second DNS lookup at connect.
    """

    def __init__(
        self,
        *,
        backend: httpcore.AsyncNetworkBackend | None = None,
    ) -> None:
        self._backend = backend or cast(httpcore.AsyncNetworkBackend, httpcore.AnyIOBackend())

    async def connect_tcp(  # noqa: ASYNC109
        self,
        host: str,
        port: int,
        timeout: float | None = None,  # noqa: ASYNC109
        local_address: str | None = None,
        socket_options: Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        """Connect to a verified resolved IP rather than resolving the hostname again."""
        try:
            records = await anyio.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as error:
            raise httpcore.ConnectError("Destination hostname could not be resolved.") from error

        addresses: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
        for record in records:
            raw_address = record[4][0].split("%", maxsplit=1)[0]
            try:
                address = ipaddress.ip_address(raw_address)
            except ValueError as error:
                raise httpcore.ConnectError(
                    "Destination hostname resolved to an invalid address."
                ) from error
            if not address.is_global or address.is_multicast or address.is_unspecified:
                raise httpcore.ConnectError(
                    "Destination hostname resolved to a private, reserved or non-unicast address."
                )
            if address not in addresses:
                addresses.append(address)

        if not addresses:
            raise httpcore.ConnectError("Destination hostname returned no usable addresses.")

        last_error: Exception | None = None
        for address in addresses:
            try:
                return await self._backend.connect_tcp(
                    host=str(address),
                    port=port,
                    timeout=timeout,
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except (httpcore.ConnectError, httpcore.TimeoutException) as error:
                last_error = error

        raise httpcore.ConnectError("Could not connect to any verified public address.") from (
            last_error
        )

    async def connect_unix_socket(  # noqa: ASYNC109
        self,
        path: str,
        timeout: float | None = None,  # noqa: ASYNC109
        socket_options: Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        """Refuse local socket access from this public-page transport."""
        raise httpcore.ConnectError("Unix-domain sockets are not allowed for public pages.")

    async def sleep(self, seconds: float) -> None:
        """Delegate the protocol's async backoff primitive."""
        await self._backend.sleep(seconds)


class _ClosableAsyncByteStream(Protocol):
    """The async response stream protocol exposed by an httpcore async pool."""

    def __aiter__(self) -> AsyncIterator[bytes]: ...

    async def aclose(self) -> None: ...


class _HttpcoreResponseStream(httpx.AsyncByteStream):
    """Adapt an httpcore response body to HTTPX's async byte-stream protocol."""

    def __init__(self, stream: _ClosableAsyncByteStream) -> None:
        self._stream = stream

    async def __aiter__(self) -> AsyncIterator[bytes]:
        async for chunk in self._stream:
            yield chunk

    async def aclose(self) -> None:
        await self._stream.aclose()


def _validate_egress_proxy_url(value: str) -> str:
    """Validate the internal HTTP proxy endpoint without consulting environment state."""
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as error:
        raise ValueError("EVENTLINK_EGRESS_PROXY_URL is invalid.") from error
    if (
        parsed.scheme != "http"
        or hostname is None
        or port is None
        or not 1 <= port <= 65535
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "EVENTLINK_EGRESS_PROXY_URL must be an internal http://host:port endpoint."
        )
    return value


def configured_egress_proxy_url() -> str | None:
    """Read the optional internal Egress proxy endpoint, failing closed if malformed."""
    value = os.environ.get("EVENTLINK_EGRESS_PROXY_URL", "").strip()
    return _validate_egress_proxy_url(value) if value else None


class PublicNetworkAsyncHTTPTransport(httpx.AsyncBaseTransport):
    """HTTPX transport using either a trusted Egress proxy or direct DNS pinning."""

    def __init__(
        self,
        *,
        max_connections: int = 2,
        max_keepalive_connections: int = 1,
        keepalive_expiry: float = 5.0,
        proxy_url: str | None = None,
    ) -> None:
        if max_connections < 1 or not 0 <= max_keepalive_connections <= max_connections:
            raise ValueError("HTTP connection limits are invalid.")
        if keepalive_expiry < 0:
            raise ValueError("HTTP keep-alive expiry must not be negative.")
        self._proxy_transport: httpx.AsyncHTTPTransport | None = None
        self._pool: httpcore.AsyncConnectionPool | None = None
        if proxy_url is not None:
            _validate_egress_proxy_url(proxy_url)
            self._proxy_transport = httpx.AsyncHTTPTransport(
                verify=ssl.create_default_context(),
                proxy=proxy_url,
                trust_env=False,
                limits=httpx.Limits(
                    max_connections=max_connections,
                    max_keepalive_connections=max_keepalive_connections,
                    keepalive_expiry=keepalive_expiry,
                ),
                http1=True,
                http2=False,
                retries=0,
            )
        else:
            self._pool = httpcore.AsyncConnectionPool(
                ssl_context=ssl.create_default_context(),
                max_connections=max_connections,
                max_keepalive_connections=max_keepalive_connections,
                keepalive_expiry=keepalive_expiry,
                http1=True,
                http2=False,
                retries=0,
                network_backend=PublicOnlyAsyncNetworkBackend(),
            )

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        """Execute a request through the configured public-only network backend."""
        if self._proxy_transport is not None:
            return await self._proxy_transport.handle_async_request(request)
        if self._pool is None:
            raise RuntimeError("Public network transport has no configured backend.")
        core_request = httpcore.Request(
            method=request.method,
            url=httpcore.URL(
                scheme=request.url.raw_scheme,
                host=request.url.raw_host,
                port=request.url.port,
                target=request.url.raw_path,
            ),
            headers=request.headers.raw,
            content=cast(AsyncIterable[bytes], request.stream),
            extensions=request.extensions,
        )
        try:
            response = await self._pool.handle_async_request(core_request)
        except httpcore.TimeoutException as error:
            raise httpx.TimeoutException(str(error), request=request) from error
        except (httpcore.NetworkError, httpcore.ProtocolError) as error:
            raise httpx.NetworkError(str(error), request=request) from error

        return httpx.Response(
            status_code=response.status,
            headers=response.headers,
            stream=_HttpcoreResponseStream(cast(_ClosableAsyncByteStream, response.stream)),
            extensions={},
            request=request,
        )

    async def aclose(self) -> None:
        """Close all pooled connections."""
        if self._proxy_transport is not None:
            await self._proxy_transport.aclose()
        if self._pool is not None:
            await self._pool.aclose()
