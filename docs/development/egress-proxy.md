# Optional Compose Egress isolation

`compose.egress.yaml` is an opt-in overlay. It is not included by the default
Compose workflow and does not alter already-running containers.

## Network model

- `backend` becomes an internal Docker network. PostgreSQL, RabbitMQ, API,
  workers, scheduler and migration jobs can communicate there, but do not get
  direct Internet egress from that network.
- `egress` is attached to `backend` and `egress_outbound`. It is the only
  application container with an outbound-capable network.
- API and worker HTTP clients use `http://egress:3128` through
  `EVENTLINK_EGRESS_PROXY_URL`.
- The proxy accepts HTTP CONNECT only, on TCP 443. It resolves the name once,
  rejects every private, reserved, multicast, unspecified or otherwise
  non-global DNS answer, then dials the validated literal IP. It does not
  perform TLS interception; end-to-end TLS remains between the client and the
  destination.
- The proxy is not published on a host port. Its internal listener is exposed
  only to containers on the backend network. The proxy container drops Linux
  capabilities, has a read-only root filesystem, a bounded PID count, memory
  limit, bounded tunnel concurrency and idle timeout.

## Validate without applying

```bash
docker compose -f compose.yaml -f compose.egress.yaml config --quiet
```

## Explicit activation

After reviewing the environment and verifying that configured external
endpoints use HTTPS, activate deliberately with:

```bash
docker compose -f compose.yaml -f compose.egress.yaml up -d --build
```

To inspect the effective network model without starting services:

```bash
docker compose -f compose.yaml -f compose.egress.yaml config
```

Do not use the overlay until all required outbound application clients have
been routed through the proxy and the egress integration test has passed.
