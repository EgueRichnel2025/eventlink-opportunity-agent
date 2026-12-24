"""Small CONNECT-only Egress proxy with DNS validation and IP pinning.

The proxy intentionally supports HTTPS CONNECT on port 443 only. It does not
inspect tunneled TLS content; its responsibility is to prevent private/reserved
network access and DNS rebinding while providing one controlled outbound path.
"""

from __future__ import annotations

import contextlib
import ipaddress
import logging
import os
import select
import socket
import socketserver
import threading
from dataclasses import dataclass
from urllib.parse import urlsplit

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_governance.value_objects import normalize_approved_host

logger = logging.getLogger(__name__)

_MAX_REQUEST_HEADER_BYTES = 8 * 1024
_CONNECT_TIMEOUT_SECONDS = 10.0
_CLIENT_HEADER_TIMEOUT_SECONDS = 10.0
_TUNNEL_IDLE_TIMEOUT_SECONDS = 120.0
_MAX_CONCURRENT_TUNNELS = 64
_ALLOWED_CONNECT_PORT = 443
_TUNNEL_SLOTS = threading.BoundedSemaphore(_MAX_CONCURRENT_TUNNELS)


@dataclass(frozen=True, slots=True)
class ResolvedPublicAddress:
    """One already-validated socket destination returned by the resolver."""

    family: int
    socket_type: int
    protocol: int
    sockaddr: tuple[object, ...]
    address: ipaddress.IPv4Address | ipaddress.IPv6Address


def _is_safe_public_address(
    address: ipaddress.IPv4Address | ipaddress.IPv6Address,
) -> bool:
    """Accept only globally routable unicast addresses, never multicast/unspecified."""
    return address.is_global and not address.is_multicast and not address.is_unspecified


def _normalize_destination_host(host: str) -> str:
    """Normalize a DNS name or canonicalize a public IP literal."""
    if not host or host != host.strip() or "%" in host:
        raise ValueError("Destination hostname is invalid.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        try:
            return normalize_approved_host(host)
        except InvalidValueObject as error:
            raise ValueError("Destination hostname is invalid.") from error
    if not _is_safe_public_address(address):
        raise PermissionError("Destination address is not globally routable unicast.")
    return str(address)


def resolve_public_destination(
    host: str, port: int = _ALLOWED_CONNECT_PORT
) -> tuple[ResolvedPublicAddress, ...]:
    """Resolve a host exactly once and reject every non-global DNS answer."""
    if type(port) is not int or port != _ALLOWED_CONNECT_PORT:
        raise PermissionError("Only HTTPS destinations on port 443 are allowed.")
    normalized_host = _normalize_destination_host(host)
    try:
        literal_address = ipaddress.ip_address(normalized_host)
    except ValueError:
        literal_address = None

    if literal_address is not None:
        family = socket.AF_INET6 if literal_address.version == 6 else socket.AF_INET
        sockaddr: tuple[object, ...] = (
            (str(literal_address), port, 0, 0)
            if family == socket.AF_INET6
            else (str(literal_address), port)
        )
        return (
            ResolvedPublicAddress(
                family=family,
                socket_type=socket.SOCK_STREAM,
                protocol=socket.IPPROTO_TCP,
                sockaddr=sockaddr,
                address=literal_address,
            ),
        )

    try:
        records = socket.getaddrinfo(
            normalized_host,
            port,
            family=socket.AF_UNSPEC,
            type=socket.SOCK_STREAM,
            proto=socket.IPPROTO_TCP,
        )
    except OSError as error:
        raise OSError("Destination hostname could not be resolved.") from error

    resolved: list[ResolvedPublicAddress] = []
    seen: set[tuple[int, str]] = set()
    for family, socket_type, protocol, _canonical_name, sockaddr in records:
        if family not in {socket.AF_INET, socket.AF_INET6}:
            raise PermissionError("Destination resolved to an unsupported address family.")
        raw_address = str(sockaddr[0]).split("%", maxsplit=1)[0]
        try:
            address = ipaddress.ip_address(raw_address)
        except ValueError as error:
            raise PermissionError("Destination resolved to an invalid IP address.") from error
        if not _is_safe_public_address(address):
            raise PermissionError(
                "Destination hostname resolved to a private, reserved or non-unicast IP."
            )
        key = (family, str(address))
        if key in seen:
            continue
        seen.add(key)
        resolved.append(
            ResolvedPublicAddress(
                family=family,
                socket_type=socket_type,
                protocol=protocol,
                sockaddr=tuple(sockaddr),
                address=address,
            )
        )

    if not resolved:
        raise OSError("Destination hostname returned no usable public addresses.")
    return tuple(resolved)


def connect_public_destination(
    host: str,
    port: int = _ALLOWED_CONNECT_PORT,
    *,
    connect_timeout_seconds: float = _CONNECT_TIMEOUT_SECONDS,
) -> socket.socket:
    """Connect to a validated literal IP without performing a second DNS lookup."""
    addresses = resolve_public_destination(host, port)
    last_error: OSError | None = None
    for destination in addresses:
        connection = socket.socket(
            destination.family,
            destination.socket_type,
            destination.protocol,
        )
        try:
            connection.settimeout(connect_timeout_seconds)
            connection.connect(destination.sockaddr)
            connection.settimeout(None)
            return connection
        except OSError as error:
            last_error = error
            connection.close()
    raise OSError("Could not connect to any verified public destination.") from last_error


def parse_connect_target(target: str) -> tuple[str, int]:
    """Parse a strict host:443 CONNECT authority without userinfo or path."""
    if not target or any(character in target for character in "\\/?#@"):
        raise ValueError("CONNECT authority is invalid.")
    try:
        parsed = urlsplit(f"//{target}")
        host = parsed.hostname
        port = parsed.port
    except ValueError as error:
        raise ValueError("CONNECT authority is invalid.") from error
    if host is None or port != _ALLOWED_CONNECT_PORT or parsed.username or parsed.password:
        raise PermissionError("Only a hostname or public IP on port 443 is allowed.")
    return _normalize_destination_host(host), port


class EgressProxyHandler(socketserver.BaseRequestHandler):
    """One bounded HTTP CONNECT request and a bidirectional byte tunnel."""

    def setup(self) -> None:
        super().setup()
        self._slot_acquired = _TUNNEL_SLOTS.acquire(blocking=False)
        if not self._slot_acquired:
            self._send_error(self.request, 503, "Egress capacity is full")
            self.request.close()

    def finish(self) -> None:
        if self._slot_acquired:
            _TUNNEL_SLOTS.release()
        super().finish()

    def handle(self) -> None:
        if not self._slot_acquired:
            return
        client = self.request
        client.settimeout(_CLIENT_HEADER_TIMEOUT_SECONDS)
        try:
            header = self._read_request_header(client)
            if header is None:
                return
            request_line, extra_data = header
            parts = request_line.decode("ascii", errors="strict").split()
            if len(parts) != 3 or parts[0].upper() != "CONNECT":
                self._send_error(client, 405, "CONNECT is required")
                return
            if parts[2] not in {"HTTP/1.0", "HTTP/1.1"}:
                self._send_error(client, 400, "Unsupported HTTP version")
                return
            try:
                host, port = parse_connect_target(parts[1])
                upstream = connect_public_destination(host, port)
            except PermissionError as error:
                logger.warning(
                    "Denied outbound CONNECT to a non-public destination.",
                    extra={"destination": parts[1], "reason": str(error)},
                )
                self._send_error(client, 403, "Destination is not permitted")
                return
            except (OSError, ValueError) as error:
                logger.info(
                    "Outbound CONNECT could not be established.",
                    extra={"destination": parts[1], "reason": str(error)},
                )
                self._send_error(client, 502, "Destination could not be reached")
                return

            try:
                client.sendall(
                    b"HTTP/1.1 200 Connection Established\r\nProxy-Agent: EventLink-Egress\r\n\r\n"
                )
                if extra_data:
                    upstream.sendall(extra_data)
                client.settimeout(None)
                self._relay(client, upstream)
            finally:
                upstream.close()
        except (OSError, UnicodeError, ValueError) as error:
            logger.debug("Egress proxy request ended: %s", error)

    def _read_request_header(self, client: socket.socket) -> tuple[bytes, bytes] | None:
        buffer = bytearray()
        while b"\r\n\r\n" not in buffer:
            if len(buffer) >= _MAX_REQUEST_HEADER_BYTES:
                self._send_error(client, 431, "Request headers too large")
                return None
            chunk = client.recv(min(2048, _MAX_REQUEST_HEADER_BYTES - len(buffer)))
            if not chunk:
                return None
            buffer.extend(chunk)
        end = buffer.index(b"\r\n\r\n")
        block = bytes(buffer[:end])
        extra_data = bytes(buffer[end + 4 :])
        request_line = block.split(b"\r\n", maxsplit=1)[0]
        return request_line, extra_data

    @staticmethod
    def _send_error(client: socket.socket, status_code: int, reason: str) -> None:
        body = reason.encode("ascii", errors="replace")
        response = (
            f"HTTP/1.1 {status_code} {reason}\r\n"
            "Connection: close\r\n"
            "Content-Type: text/plain; charset=utf-8\r\n"
            f"Content-Length: {len(body)}\r\n\r\n"
        ).encode("ascii") + body
        with contextlib.suppress(OSError):
            client.sendall(response)

    @staticmethod
    def _relay(client: socket.socket, upstream: socket.socket) -> None:
        peers: dict[socket.socket, socket.socket] = {client: upstream, upstream: client}
        open_sockets = {client, upstream}
        while open_sockets:
            readable, _, exceptional = select.select(
                tuple(open_sockets),
                (),
                tuple(open_sockets),
                _TUNNEL_IDLE_TIMEOUT_SECONDS,
            )
            if exceptional or not readable:
                break
            for source in readable:
                try:
                    data = source.recv(64 * 1024)
                except OSError:
                    data = b""
                destination = peers[source]
                if data:
                    try:
                        destination.sendall(data)
                    except OSError:
                        open_sockets.clear()
                        break
                else:
                    open_sockets.discard(source)
                    with contextlib.suppress(OSError):
                        destination.shutdown(socket.SHUT_WR)


class _EgressThreadingTCPServer(socketserver.ThreadingTCPServer):
    """Threaded proxy server with bounded request acceptance and concurrency."""

    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 64


def main() -> None:
    """Run the standalone container Egress gateway."""
    host = os.environ.get("EVENTLINK_EGRESS_PROXY_HOST", "0.0.0.0").strip()
    raw_port = os.environ.get("EVENTLINK_EGRESS_PROXY_PORT", "3128")
    try:
        port = int(raw_port)
    except ValueError as error:
        raise SystemExit("EVENTLINK_EGRESS_PROXY_PORT must be an integer.") from error
    if not host or not 1 <= port <= 65535:
        raise SystemExit("Egress proxy bind host/port are invalid.")
    server = _EgressThreadingTCPServer((host, port), EgressProxyHandler)
    logger.info("EventLink Egress proxy listening on %s:%s", host, port)
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()


if __name__ == "__main__":
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper())
    main()
