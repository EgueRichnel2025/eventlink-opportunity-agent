"""Network-layer tests for DNS-pinned public-only page retrieval."""

import socket
from collections.abc import Iterable
from typing import Any, cast

import anyio
import httpcore
import httpx
import pytest

from opportunity_agent.integrations.common.http.public_network_transport import (
    PublicNetworkAsyncHTTPTransport,
    PublicOnlyAsyncNetworkBackend,
    configured_egress_proxy_url,
)


class RecordingNetworkBackend(httpcore.AsyncNetworkBackend):
    """Record the literal address passed to the socket backend."""

    def __init__(self) -> None:
        self.connected_hosts: list[str] = []

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,  # noqa: ASYNC109
        local_address: str | None = None,
        socket_options: Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        self.connected_hosts.append(host)
        return cast(httpcore.AsyncNetworkStream, object())

    async def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,  # noqa: ASYNC109
        socket_options: Iterable[httpcore.SOCKET_OPTION] | None = None,
    ) -> httpcore.AsyncNetworkStream:
        raise AssertionError("Unix sockets must not be used.")

    async def sleep(self, seconds: float) -> None:
        return None


def dns_record(address: str, port: int = 443):
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    return (family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (address, port))


@pytest.mark.asyncio
async def test_backend_pins_socket_connection_to_verified_public_ip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = RecordingNetworkBackend()

    async def resolve(host: str, port: int, *, type: int):
        assert host == "approved.example"
        assert port == 443
        assert type == socket.SOCK_STREAM
        return [dns_record("93.184.216.34", port)]

    monkeypatch.setattr(anyio, "getaddrinfo", resolve)
    result = await PublicOnlyAsyncNetworkBackend(backend=backend).connect_tcp(
        host="approved.example",
        port=443,
    )

    assert result is not None
    assert backend.connected_hosts == ["93.184.216.34"]


@pytest.mark.asyncio
async def test_backend_rejects_mixed_public_and_private_dns_answers_before_connect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = RecordingNetworkBackend()

    async def resolve(_host: str, port: int, *, type: int):
        return [
            dns_record("93.184.216.34", port),
            dns_record("127.0.0.1", port),
        ]

    monkeypatch.setattr(anyio, "getaddrinfo", resolve)

    with pytest.raises(httpcore.ConnectError, match="private, reserved or non-unicast"):
        await PublicOnlyAsyncNetworkBackend(backend=backend).connect_tcp(
            host="approved.example",
            port=443,
        )

    assert backend.connected_hosts == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "address",
    [
        "10.0.0.8",
        "169.254.1.2",
        "192.0.2.20",
        "224.0.0.1",
        "239.255.255.250",
        "255.255.255.255",
        "::1",
        "ff02::1",
    ],
)
async def test_backend_rejects_non_public_address_ranges(
    monkeypatch: pytest.MonkeyPatch,
    address: str,
) -> None:
    backend = RecordingNetworkBackend()

    async def resolve(_host: str, port: int, *, type: int):
        return [dns_record(address, port)]

    monkeypatch.setattr(anyio, "getaddrinfo", resolve)

    with pytest.raises(httpcore.ConnectError, match="private, reserved or non-unicast"):
        await PublicOnlyAsyncNetworkBackend(backend=backend).connect_tcp(
            host="approved.example",
            port=443,
        )

    assert backend.connected_hosts == []


@pytest.mark.asyncio
async def test_backend_fails_closed_when_dns_returns_no_addresses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def resolve(
        _host: str,
        _port: int,
        *,
        type: int,
    ) -> list[tuple[Any, ...]]:
        return []

    monkeypatch.setattr(anyio, "getaddrinfo", resolve)

    with pytest.raises(httpcore.ConnectError, match="no usable addresses"):
        await PublicOnlyAsyncNetworkBackend(backend=RecordingNetworkBackend()).connect_tcp(
            host="approved.example",
            port=443,
        )


@pytest.mark.asyncio
async def test_httpx_transport_blocks_private_dns_before_opening_a_socket(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def resolve(_host: str, port: int, *, type: int):
        return [dns_record("10.20.30.40", port)]

    monkeypatch.setattr(anyio, "getaddrinfo", resolve)
    async with httpx.AsyncClient(
        transport=PublicNetworkAsyncHTTPTransport(),
        trust_env=False,
    ) as client:
        with pytest.raises(httpx.NetworkError, match="private, reserved or non-unicast"):
            await client.get("https://approved.example/health")


@pytest.mark.parametrize(
    "value",
    [
        "https://egress:3128",
        "socks5://egress:1080",
        "http://user:password@egress:3128",
        "http://egress:3128/path",
        "http://egress",
        "http://egress:70000",
    ],
)
def test_configured_egress_proxy_rejects_unsafe_or_ambiguous_urls(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    monkeypatch.setenv("EVENTLINK_EGRESS_PROXY_URL", value)

    with pytest.raises(ValueError):
        configured_egress_proxy_url()


def test_configured_egress_proxy_accepts_internal_http_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EVENTLINK_EGRESS_PROXY_URL", "http://egress:3128")

    assert configured_egress_proxy_url() == "http://egress:3128"


@pytest.mark.asyncio
async def test_transport_can_be_constructed_with_the_internal_egress_proxy() -> None:
    transport = PublicNetworkAsyncHTTPTransport(proxy_url="http://egress:3128")
    try:
        assert vars(transport).get("_proxy_transport") is not None
        assert vars(transport).get("_pool") is None
    finally:
        await transport.aclose()
