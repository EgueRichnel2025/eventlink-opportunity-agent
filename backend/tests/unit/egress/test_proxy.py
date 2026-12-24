"""Unit tests for the CONNECT-only, public-destination Egress gateway."""

from __future__ import annotations

import socket
import socketserver
import threading
from collections.abc import Callable
from typing import Any, cast

import httpx
import pytest

from opportunity_agent.egress import proxy
from opportunity_agent.integrations.common.http.public_network_transport import (
    PublicNetworkAsyncHTTPTransport,
)


def dns_record(address: str, port: int = 443) -> tuple[Any, ...]:
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    sockaddr = (address, port, 0, 0) if family == socket.AF_INET6 else (address, port)
    return (family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", sockaddr)


def test_resolver_returns_only_global_addresses_and_normalizes_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, int]] = []

    def resolve(host: str, port: int, **kwargs: object) -> list[tuple[Any, ...]]:
        calls.append((host, port))
        assert kwargs["family"] == socket.AF_UNSPEC
        assert kwargs["type"] == socket.SOCK_STREAM
        return [
            dns_record("93.184.216.34", port),
            dns_record("2606:2800:220:1:248:1893:25c8:1946", port),
        ]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)

    resolved = proxy.resolve_public_destination("Example.COM.")

    assert [str(item.address) for item in resolved] == [
        "93.184.216.34",
        "2606:2800:220:1:248:1893:25c8:1946",
    ]
    assert calls == [("example.com", 443)]


def test_resolver_rejects_mixed_public_and_private_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def resolve(_host: str, port: int, **_kwargs: object) -> list[tuple[Any, ...]]:
        return [dns_record("93.184.216.34", port), dns_record("10.0.0.12", port)]

    monkeypatch.setattr(socket, "getaddrinfo", resolve)

    with pytest.raises(PermissionError, match="private, reserved or non-unicast"):
        proxy.resolve_public_destination("approved.example")


def test_resolver_rejects_private_literal_without_dns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden_resolve(*_args: object, **_kwargs: object) -> list[tuple[Any, ...]]:
        raise AssertionError("An IP literal must not be resolved through DNS.")

    monkeypatch.setattr(socket, "getaddrinfo", forbidden_resolve)

    with pytest.raises(PermissionError, match="not globally routable"):
        proxy.resolve_public_destination("127.0.0.1")


def test_resolver_rejects_every_non_public_address_range(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for address in (
        "10.0.0.1",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "127.0.0.1",
        "192.0.2.1",
        "198.18.0.1",
        "224.0.0.1",
        "239.255.255.250",
        "255.255.255.255",
        "::1",
        "ff02::1",
        "fc00::1",
        "fe80::1",
    ):

        def resolve(
            _host: str,
            port: int,
            *,
            _address: str = address,
            **_kwargs: object,
        ) -> list[tuple[Any, ...]]:
            return [dns_record(_address, port)]

        monkeypatch.setattr(socket, "getaddrinfo", resolve)
        with pytest.raises(PermissionError):
            proxy.resolve_public_destination("approved.example")


def test_resolver_rejects_empty_dns_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_records(*_args: object, **_kwargs: object) -> list[tuple[Any, ...]]:
        return []

    monkeypatch.setattr(socket, "getaddrinfo", no_records)

    with pytest.raises(OSError, match="no usable public addresses"):
        proxy.resolve_public_destination("approved.example")


def test_resolver_rejects_non_https_port(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden_resolve(*_args: object, **_kwargs: object) -> list[tuple[Any, ...]]:
        raise AssertionError("A disallowed port must be rejected before DNS.")

    monkeypatch.setattr(socket, "getaddrinfo", forbidden_resolve)

    with pytest.raises(PermissionError, match="port 443"):
        proxy.resolve_public_destination("approved.example", 80)


def test_connect_uses_resolved_literal_ip_without_second_dns_lookup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: dict[str, Any] = {}

    def resolve(_host: str, port: int, **_kwargs: object) -> list[tuple[Any, ...]]:
        return [dns_record("93.184.216.34", port)]

    class FakeSocket:
        def __init__(self, family: int, socket_type: int, protocol: int) -> None:
            observed["family"] = family
            observed["socket_type"] = socket_type
            observed["protocol"] = protocol

        def settimeout(self, timeout: float | None) -> None:
            observed.setdefault("timeouts", []).append(timeout)

        def connect(self, sockaddr: tuple[object, ...]) -> None:
            observed["sockaddr"] = sockaddr

        def close(self) -> None:
            observed["closed"] = True

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    monkeypatch.setattr(socket, "socket", FakeSocket)

    connection = proxy.connect_public_destination("approved.example")

    assert isinstance(connection, FakeSocket)
    assert observed["sockaddr"] == ("93.184.216.34", 443)
    assert observed["timeouts"] == [10.0, None]


@pytest.mark.parametrize(
    "target",
    [
        "approved.example:80",
        "approved.example:8443",
        "user@approved.example:443",
        "approved.example:443/path",
        "approved.example:443?redirect=1",
        "localhost:443",
        "127.0.0.1:443",
    ],
)
def test_connect_target_rejects_unsafe_authorities(target: str) -> None:
    with pytest.raises((ValueError, PermissionError)):
        proxy.parse_connect_target(target)


def test_connect_target_accepts_https_dns_and_public_ip_literals() -> None:
    assert proxy.parse_connect_target("API.Example.COM.:443") == ("api.example.com", 443)
    assert proxy.parse_connect_target("93.184.216.34:443") == ("93.184.216.34", 443)


class _ProxyTestServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def _read_header(connection: socket.socket) -> bytes:
    response = bytearray()
    while b"\r\n\r\n" not in response:
        response.extend(connection.recv(1024))
    return bytes(response)


def _run_proxy_test(
    monkeypatch: pytest.MonkeyPatch,
    connect: Callable[[str, int], socket.socket],
    request_bytes: bytes,
) -> tuple[bytes, socket.socket, _ProxyTestServer]:
    monkeypatch.setattr(proxy, "connect_public_destination", connect)
    server = _ProxyTestServer(("127.0.0.1", 0), proxy.EgressProxyHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = socket.create_connection(cast(tuple[str, int], server.server_address), timeout=2)
    client.settimeout(2)
    client.sendall(request_bytes)
    response = _read_header(client)
    return response, client, server


def test_connect_proxy_establishes_a_bidirectional_tunnel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    upstream, upstream_peer = socket.socketpair()
    observed: list[tuple[str, int]] = []

    def connect(host: str, port: int) -> socket.socket:
        observed.append((host, port))
        return upstream

    response, client, server = _run_proxy_test(
        monkeypatch,
        connect,
        b"CONNECT api.example:443 HTTP/1.1\r\nHost: api.example:443\r\n\r\n",
    )
    try:
        assert response.startswith(b"HTTP/1.1 200 Connection Established")
        assert observed == [("api.example", 443)]
        client.sendall(b"client-payload")
        assert upstream_peer.recv(1024) == b"client-payload"
        upstream_peer.sendall(b"upstream-payload")
        assert client.recv(1024) == b"upstream-payload"
    finally:
        client.close()
        upstream_peer.close()
        server.shutdown()
        server.server_close()


def test_connect_proxy_returns_403_for_a_private_destination(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def deny(_host: str, _port: int) -> socket.socket:
        raise PermissionError("Destination hostname resolved to a private address.")

    response, client, server = _run_proxy_test(
        monkeypatch,
        deny,
        b"CONNECT metadata.example:443 HTTP/1.1\r\nHost: metadata.example\r\n\r\n",
    )
    try:
        assert response.startswith(b"HTTP/1.1 403 Destination is not permitted")
    finally:
        client.close()
        server.shutdown()
        server.server_close()


def test_connect_proxy_refuses_non_connect_methods(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden_connect(_host: str, _port: int) -> socket.socket:
        raise AssertionError("Non-CONNECT methods must not create outbound connections.")

    response, client, server = _run_proxy_test(
        monkeypatch,
        forbidden_connect,
        b"GET https://api.example/path HTTP/1.1\r\nHost: api.example\r\n\r\n",
    )
    try:
        assert response.startswith(b"HTTP/1.1 405 CONNECT is required")
    finally:
        client.close()
        server.shutdown()
        server.server_close()


@pytest.mark.asyncio
async def test_httpx_https_request_uses_egress_proxy_and_proxy_blocks_private_destination(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: list[tuple[str, int]] = []

    def deny_private_destination(host: str, port: int) -> socket.socket:
        observed.append((host, port))
        raise PermissionError("Destination hostname resolved to a private address.")

    monkeypatch.setattr(proxy, "connect_public_destination", deny_private_destination)
    server = _ProxyTestServer(("127.0.0.1", 0), proxy.EgressProxyHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    proxy_url = f"http://127.0.0.1:{server.server_address[1]}"
    transport = PublicNetworkAsyncHTTPTransport(proxy_url=proxy_url)
    try:
        async with httpx.AsyncClient(transport=transport, timeout=2) as client:
            with pytest.raises(httpx.HTTPError):
                await client.get("https://metadata.example/latest/meta-data/")
        assert observed == [("metadata.example", 443)]
    finally:
        await transport.aclose()
        server.shutdown()
        server.server_close()
