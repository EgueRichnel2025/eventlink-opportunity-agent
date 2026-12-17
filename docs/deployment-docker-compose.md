This Compose stack runs PostgreSQL 18.7 (postgres:18.7-alpine3.25), RabbitMQ 4.4.2
(rabbitmq:4.4.2-management-alpine), the FastAPI administration service, the schema
migration job, and the Dramatiq source-connector worker. The application image uses
Python 3.14 and pins uv 0.13.15. The API port is bound to loopback only by default.
The periodic scheduler is opt-in through the automation profile because it must not
start until at least one operator-owned RSS/Atom source is configured and approved.

## Prerequisites

- Docker Engine with the Compose v2 plugin and permission to access its daemon.
- Outbound image access for the first build and image pulls.
- A Docker daemon account is highly privileged: membership in the `docker` group is
  effectively root-equivalent. Prefer rootless Docker where supported, or have an
  administrator grant only the access appropriate for the workstation.
- A secure `.env` file; do not commit it.
- If the repository is on NTFS/exFAT or another filesystem that does not enforce POSIX
  modes, keep the actual .env in a private home-directory folder (0700 folder,
  0600 file) and symlink it from the repository. chmod on the external drive alone
  may not protect credentials.

## First start

```bash
cp .env.example .env
# Edit .env. Replace both example passwords with independent random values.
# Keep passwords URL-safe in the database and AMQP URLs, or percent-encode them.
# The RabbitMQ default vhost / is URL-encoded as %2F in RABBITMQ_URL.
docker compose config --quiet
docker compose build
docker compose up -d postgres rabbitmq
docker compose up -d migrate
docker compose up -d api worker
docker compose ps
docker compose logs --tail=100 migrate api worker
```

The default RabbitMQ virtual host is /. In RABBITMQ_URL, encode this vhost as
/%2F (for example, amqp://user:password@rabbitmq:5672/%2F). A trailing //
is parsed by Pika as an empty virtual-host name and causes broker vhost not found
connection errors. Keep credentials URL-safe or percent-encode reserved characters.

The migration job must exit successfully before the worker starts. PostgreSQL and
RabbitMQ data are held in named volumes. No database, AMQP, or management ports are
published on the host by default.

## Administration API and owner authentication

The API is available at http://127.0.0.1:8000 by default. Its liveness endpoint is
/health/live and its readiness endpoint is /health/ready. Compose binds the port to
127.0.0.1, not to all host interfaces. Set EVENTLINK_API_PORT to change the host port.

Before using source-governance routes, configure ACCESS_TOKEN_ISSUER,
ACCESS_TOKEN_AUDIENCE, and ACCESS_TOKEN_JWKS_URL for the real OIDC provider. Also set
SOURCE_GOVERNANCE_OWNER_ISSUER to the exact issuer and SOURCE_GOVERNANCE_OWNER_SUBJECT
to the exact sub claim of the project owner. The owner issuer must match the verified
token issuer. Do not use an email address unless it is actually the stable sub claim.
With incomplete OIDC settings, the API stays available for health checks but protected
administration fails closed. With no owner identity, governance changes are forbidden.

The owner-only routes are POST /api/v1/admin/sources to register a source in
REVIEW_REQUIRED and POST /api/v1/admin/sources/{source_id}/approve to approve exact
method/operation/MIME/purpose tuples. Registration does not grant collection rights.
Approval must reflect the publisher terms and the specific intended processing.

## Enable periodic automation

Leave `SOURCE_CONNECTOR_RSS_FEEDS=[]` until an operator has created and approved a
source in the source-governance API and established outbound DNS/egress controls.
Then set it to a JSON array, for example (replace every value with the actual approved
source and endpoint):

```json
[
  {
    "source_id": "00000000-0000-4000-8000-000000000000",
    "feed_url": "https://feeds.example.org/opportunities.xml",
    "content_type": "application/rss+xml",
    "request_timeout_seconds": 8,
    "max_feed_bytes": 2097152
  }
]
```

The UUID and URL above are placeholders, not a usable source. The source must already
be registered and approved with exact `CHECK_HEALTH`, `DISCOVER`, and `STORE_CONTENT`
scopes and the corresponding MIME type and purposes. The DNS rebinding/private-address
caveat documented in `backend/README.md` remains: enforce outbound egress policy at the
host/network layer before enabling arbitrary operator-supplied hostnames.

After changing `.env`, recreate the worker and start the single scheduler instance:

```bash
docker compose up -d --force-recreate worker
docker compose --profile automation up -d scheduler
docker compose logs -f scheduler worker
```

The scheduler uses a bounded on-failure:5 restart policy so invalid source
configuration does not create an endless restart loop. With an empty RSS allowlist,
keep the scheduler stopped; its fail-closed startup check will reject that state.

Run exactly one scheduler per deployment. Multiple workers are supported; scheduler
replicas are not coordinated and would enqueue duplicate periodic work.

## Operations

```bash
docker compose ps
docker compose logs --tail=200 postgres rabbitmq migrate worker scheduler
docker compose restart worker
docker compose --profile automation stop scheduler
docker compose down                 # preserves named data volumes
docker compose down -v              # DESTRUCTIVE: removes PostgreSQL and RabbitMQ data
```

Back up PostgreSQL before upgrades and before destructive volume operations. The
`migrate` service applies Alembic `head`; it does not create a source authorization or
approve a source. OIDC/JWKS issuer, audience, keys, and source-governance owner identity
must still be configured separately before protected administration can be used.

## Security boundaries

- `.env` is ignored by Git and excluded from the Docker build context.
- Containers run as a non-root application user where applicable; `no-new-privileges`
  is enabled and service containers share only a private Compose network.
- Database and RabbitMQ ports are not exposed to the host by default.
- RSS URLs are operator configuration, never task-message input.
- Health checks only establish process/service readiness; they do not prove a source is
  approved, reachable, or safe to contact.
- This is a single-host deployment baseline, not a high-availability or production
  secrets-management design. Use managed secrets, network egress controls, backups,
  image scanning, and a coordinated scheduler deployment for production.
