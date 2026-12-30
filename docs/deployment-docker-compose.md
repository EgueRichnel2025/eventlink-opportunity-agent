This Compose stack runs PostgreSQL 18.7 (postgres:18.7-alpine3.25), RabbitMQ 4.4.2
(rabbitmq:4.4.2-management-alpine), the FastAPI administration service, the schema
migration job, and the Dramatiq source-connector worker. The application image uses
Python 3.14 and pins uv 0.13.15. The API port is bound to loopback only by default.
The periodic scheduler is opt-in through the automation profile because it must not
start until at least one operator-owned RSS/Atom or Grants.gov source is configured
and approved.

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

The repository's current Alembic head is
`0020_match_resolution_acquisition_rotation`. Revisions 0014–0020 add append-only
candidate evaluations, version-scoped identity-resolution cases, evidence-change
wakeups, durable acquisition attempts and fair queue rotation. Revision 0016 widens
`alembic_version.version_num` to `VARCHAR(128)` so the longer revision identifiers
can be stored. The migration job applies the repository's current Alembic head on a
fresh deployment; for an existing shared database, inspect its current revision,
review the full upgrade path, and confirm a verified backup and rollback/recovery plan
before running the one-shot migration job. Application processes do not run migrations
themselves.

## Dramatiq worker startup

The worker entry point imports every actor used by the scheduler and declares the
`source-connectors` queue before Dramatiq starts its concurrent consumers. RabbitMQ
therefore has the primary queue and its `.DQ` (delayed) and `.XQ` (dead-letter)
queues before consumer threads begin polling. This avoids a startup race in which an
auxiliary consumer can receive `NOT_FOUND` before the corresponding queue is created.

A new actor or queue is not available to an already-running worker: rebuild the
application image and recreate the worker after reviewing the schema and deployment
order below. A healthy RabbitMQ container alone does not prove that the worker image
contains the current actor declarations.

For a real broker smoke test during development, run
`./scripts/development/smoke_rabbitmq_worker.sh`. It builds a separate temporary image,
uses an isolated RabbitMQ vhost and a PostgreSQL database ending in `_test`, and refuses
to run against the active application database or a test database that already contains
identity-resolution cases. The script creates and removes its temporary broker user,
database role and worker container. By default it expects a cloned database named
`eventlink_upgrade_test` at revision 0020; override `EVENTLINK_SMOKE_DATABASE_NAME` only
with another verified disposable clone. This test executes database-only re-evaluation
and does not contact external source connectors.

To exercise the complete matching lifecycle on synthetic data, run
`./scripts/development/smoke_matching_pipeline.sh`. Unlike the broker smoke, this test
creates a brand-new disposable PostgreSQL database (default name
`eventlink_matching_smoke_test`), applies all repository migrations, and seeds two
synthetic Grants.gov-shaped publications. It then checks candidate retrieval, an initial
`INSUFFICIENT_EVIDENCE` evaluation and a `WAITING_FOR_EVIDENCE` case. After persisting
two explicit official identifiers, the smoke consumes both assertion outbox events,
checks the case's transition to `READY_FOR_REEVALUATION`, and runs the real bounded
`ReevaluateReadyMatchResolutionCases` use case. That worker produces a
`DECISIVE_DISTINCT` evaluation, persists the DISTINCT decision and `cannot-link`
constraint, and closes the case as `RESOLVED`. The successful distinct case must contain `opened`, two `evidence_changed` revisions,
then `resolved`. The same smoke also creates a second case whose target canonical snapshot
links two source publications with conflicting explicit official identifiers. After the
three evidence events wake that case, the READY worker must produce `INTERNAL_CONFLICT`,
keep the case in `WAITING_FOR_EVIDENCE`, and persist no pair decision or active
`cannot-link` constraint. Its audit history must end with `evidence_refreshed`. The smoke also reads the owner open-case repository against PostgreSQL in each lifecycle
state: the initial WAITING case is listed, the evidence wake-up appears as READY, a
resolved case disappears, and a contradictory case is listed as READY before
reevaluation then WAITING after its internal conflict is refreshed. It verifies the
open-case count at every transition. The test performs no external HTTP requests and
does not alter the existing upgrade-test clone.
It refuses to overwrite a pre-existing database or target the active application database,
and removes its temporary database, PostgreSQL role and image on exit. Set
`EVENTLINK_MATCHING_SMOKE_DATABASE_NAME` only when choosing a different, unused name
ending in `_test`.

## Administration API and owner authentication

### Configure a no-cost ZITADEL Cloud OIDC instance

The ZITADEL Cloud Free plan currently lists 100 daily active users. Create an account
and an instance in ZITADEL Cloud, then create one Project named EventLink Opportunity
Agent. Within that project create an API application (the resource server) and a
User Agent application for the administrator browser login. Configure the User Agent
application for Authorization Code with PKCE, set its token type to JWT, and add this
exact redirect URI: http://127.0.0.1:8100/docs/oauth2-redirect. Enable Development
Mode only for this local HTTP redirect. Do not enable wildcard redirect URIs.

Open the instance OIDC discovery document at
https://YOUR-INSTANCE/.well-known/openid-configuration. Copy its exact issuer,
authorization_endpoint, token_endpoint and jwks_uri into the corresponding
ACCESS_TOKEN_ISSUER, ACCESS_TOKEN_AUTHORIZATION_URL, ACCESS_TOKEN_TOKEN_URL and
ACCESS_TOKEN_JWKS_URL settings. Set ACCESS_TOKEN_CLIENT_ID to the public client ID
of the User Agent application. Set ACCESS_TOKEN_AUDIENCE to the project ID used by
the API resource server. Add the ZITADEL project-audience scope to
ACCESS_TOKEN_REQUIRED_SCOPES as a JSON array containing
urn:zitadel:iam:org:project:id:YOUR-PROJECT-ID:aud. This scope requests that the
project ID is added to the access-token audience. The API validates signatures via
the issuer JWKS; do not use opaque access tokens or ID tokens for API calls.

After saving the settings, recreate the API with
docker compose up -d --force-recreate api. Open /docs, click Authorize and sign in
with the owner user. Swagger UI uses PKCE and sends the access token as Bearer.

The owner console at `/admin/match-resolution-cases/` also uses Authorization Code
with PKCE in the browser. On the same ZITADEL application configured by
`ACCESS_TOKEN_CLIENT_ID`, register the exact callback URI
`http://127.0.0.1:8100/admin/match-resolution-cases/` in addition to the Swagger
callback. Add the exact origin `http://127.0.0.1:8100` under Additional Origins so
the browser can exchange the authorization code at the token endpoint (CORS). For a
production HTTPS host, register its exact console callback URI and origin instead.
Do not add wildcard redirect URIs or origins. The console stores the PKCE verifier
and state only for the pending redirect in sessionStorage; it never stores access
tokens in browser storage. The token remains in page memory and is discarded when
the tab is reloaded or disconnected. The API auth-config endpoint exposes only the
public client ID, authorization/token URLs and scopes; it does not expose issuer,
audience, JWKS settings or any client secret.

Read the verified token claims locally and set SOURCE_GOVERNANCE_OWNER_ISSUER to its
iss claim and SOURCE_GOVERNANCE_OWNER_SUBJECT to its stable sub claim. Do not put an
email address in the subject field unless it is literally the issuer-provided sub.
Restart the API again after setting the owner identity. Keep client IDs public, but
never commit access tokens, private keys, passwords or refresh tokens.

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

The owner-only routes include GET /api/v1/admin/sources to inspect current source
decisions, GET /api/v1/admin/sources/{source_id}/history to inspect immutable decision
history, POST /api/v1/admin/sources to register a source in REVIEW_REQUIRED, and
POST /api/v1/admin/sources/{source_id}/approve to approve exact method/operation/MIME/
purpose tuples. The current-source GET route supports bounded limit/offset pagination,
status filtering, case-insensitive name search through q, a timezone-aware
review_due_before cutoff, and a separate operational_status filter for the latest
technical observation (ENABLED, DEGRADED, RATE_LIMITED, AUTH_REQUIRED, UNAVAILABLE,
or DISABLED), and a timezone-aware operational_observed_before cutoff to find old
health observations. The freshness cutoff can be combined with the operational status.
Operational status is independent of governance approval; sources without a technical
observation are excluded when either operational filter is supplied. These read filters
do not change or suspend a source. The history GET route is separately owner-authorized and
returns the source's revisions newest-first with bounded pagination.
The cutoff includes only current decisions with a non-null review_due_at no later than
the supplied timestamp. These filters are read-only and do not trigger a review or a
status transition. Registration does not grant collection rights. Approval must reflect
the publisher terms and the specific intended processing.

The owner-only matching review routes are GET
`/api/v1/admin/match-resolution-cases/waiting` and GET
`/api/v1/admin/match-resolution-cases/open`. The first remains limited to
`WAITING_FOR_EVIDENCE`; the second returns both `WAITING_FOR_EVIDENCE` and
`READY_FOR_REEVALUATION`, so cases that are ready but still blocked by a decision
constraint remain visible for operator review. Both routes use bounded `limit` /
`offset` pagination and the configured project-owner identity. They are read-only:
they do not acquire evidence, reevaluate candidates, change case state, or record a
decision. A READY case is still unresolved until its matching workflow records a
terminal resolution or supersession.

The owner-only detail route is GET
`/api/v1/admin/match-resolution-cases/{case_id}`. It returns the current case and
evaluation (including the evidence-basis references), a page of immutable lifecycle
revisions ordered oldest-first, and the case's governed acquisition-attempt metadata.
Every history item embeds the exact immutable historical evaluation referenced by that
revision, including its candidate snapshot and versions, retrieval methods/score,
evaluation status and outcome, policy version, evaluation timestamp, rationale, source
comparison count and assertion-basis references. Historical values are loaded by the
revision's `evaluation_id`; they are never reconstructed from or overwritten by the
current case evaluation. Repeated evaluation IDs in multiple lifecycle revisions reuse
the same immutable evaluation snapshot.
Use `history_limit` (1–100, default 100) and `history_offset` (0–10000, default 0)
to page the revision history; `history_total_count` always reports the full revision
count and is checked against the case's current revision number. Acquisition attempts
have their own `attempt_limit` (1–100, default 100) and `attempt_offset` (0–10000,
default 0); `acquisition_attempt_total_count` reports the complete count independently
of the selected page. The underlying per-case acquisition budget defaults to 12 attempts
and is configurable through the matching budget policy; the HTTP page remains bounded
regardless of that policy value. Attempts are returned with outcome, retry, result-count
and error-code metadata. Raw search terms and retrieved source content are not included.
Unknown case IDs return `404`; the route also fails closed when its
service is not configured and enforces the same project-owner authorization as the
queue routes.

A lightweight read-only browser console is served at
/admin/match-resolution-cases/. It uses the open queue and case-detail endpoints
above to display the owner queue, current field assessments, exact assertions and
observations, historical field assessments, and acquisition-attempt metadata. The
static page itself contains no case data; the API still enforces owner authorization.
The bearer token is entered into the page for the current tab session only and is not
written to local storage or included in a URL. The console has no mutation controls.


The detail payload also exposes a source-level assertion trace. **current_assertions**
contains the exact extracted assertions referenced by the current evaluation basis.
Each **history[].evaluation.assertions** array contains the assertions referenced by
that historical evaluation, not by the current case. Every trace includes the typed
field value, explicit/inferred status, confidence, extraction/analyzer versions, and
the exact immutable **source_item_id** / **source_item_version** used by the extractor.
The nested **source** object identifies the publication (title, original and canonical
URLs, connector, source ID, content fingerprint, and available publication/retrieval
dates). Each assertion's **evidence** array identifies its captured observation with
the locator kind/path, observed value, quote when available, and capture timestamp.

The response also includes **current_field_assessments** and, for each historical
snapshot, **history[].evaluation.field_assessments**. These arrays contain the full
set of field outcomes from each exact extraction batch referenced by the evaluation:
explicit, inferred, missing, or conflicting. A missing field includes its explicit
reason; a conflicting field retains the identifiers of all assertions that disagree.
Each outcome is tied to its source publication version, analyzer/prompt/schema versions,
and assessed_at timestamp. This makes absence and disagreement visible without
pretending that an unreported field has a value.

These references are resolved in batches within the same read-only transaction;
historical publication versions are never replaced with their current version.
Missing assertion or source-version references fail closed as persistence-integrity
errors instead of returning a misleading partial trace. The endpoint does not expose
the full normalized document, raw provider payload, or internal raw-content reference.

## Enable periodic automation

The scheduler receives all bounded SOURCE_AUTOMATION_* settings through Compose.
The optional identity jobs are disabled when their interval variables are unset or
empty; their batch limits remain available independently:

- SOURCE_AUTOMATION_MATCH_RESOLUTION_INTERVAL_SECONDS: re-evaluate durable READY
  identity cases; optional, 60–86400 seconds, batch limit defaults to 50.
- SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_INTERVAL_SECONDS: acquire
  complementary evidence for WAITING cases; optional, 60–86400 seconds, batch limit
  defaults to 10.
- SOURCE_AUTOMATION_MATCH_RESOLUTION_LIMIT and
  SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_LIMIT: batch limits, each 1–100.

Set the interval only when that schedule is intended. In particular, do not enable
complementary acquisition until the source has an explicit governance approval for
identity_resolution_evidence_acquisition and the required operation/content scopes.
An empty interval is interpreted as disabled; the container does not need a numeric
placeholder to start.

For example, an operator who has approved the complementary acquisition purpose may
place these lines in the private .env file:

~~~dotenv
SOURCE_AUTOMATION_MATCH_RESOLUTION_INTERVAL_SECONDS=300
SOURCE_AUTOMATION_MATCH_RESOLUTION_LIMIT=50
SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_INTERVAL_SECONDS=900
SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_LIMIT=10
~~~

Then recreate only the scheduler container after reviewing the effective Compose
configuration. Do not enable acquisition merely to test scheduler startup.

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

### Grants.gov public API adapter

For the approved Grants.gov source, set `SOURCE_CONNECTOR_GRANTS_GOV` to one JSON object
in `.env`. Use the source UUID returned by the source-governance API:

```json
{
  "source_id": "01a29239-ab13-711b-80ca-3e70db600b5a",
  "max_results_per_discovery": 10,
  "request_timeout_seconds": 12
}
```

The adapter calls only the documented public `search2` and `fetchOpportunity` endpoints.
It preflights `DISCOVER` and `FETCH_DETAILS` before network access, then rechecks
`STORE_CONTENT` before each persistence operation. It stores source IDs, titles, agency,
dates, applicant eligibility and funding metadata with provenance; full synopsis text and
attachments are not persisted. A health probe uses a one-result `DISCOVER` request.

Discovery is paginated with the provider's `hitCount`, `startRecord` and `startRecordNum`
fields. The worker resumes from a durable PostgreSQL cursor keyed by source ID and a
fingerprint of the search filters; it advances the cursor only after the returned page has
been persisted. The cursor stores the last page's ID fingerprint and uses a compare-and-swap
update so concurrent deliveries cannot silently overwrite a newer offset. When the provider
returns an empty page beyond a shrunken result set, the connector restarts at offset zero.
A repeated adjacent page is treated as a degraded/stalled connector result rather than
silently advancing. After the final page, the next cycle wraps to offset zero so newly
published or changed opportunities can be rediscovered. This is offset pagination, not a
provider snapshot: insertions/removals during a sweep can shift page boundaries, so source
identity deduplication and subsequent sweeps remain necessary.

The current operator configuration caps each Grants.gov discovery at 10 details per run.
With a 30-minute discovery interval and a stable 804-result result set, a full sweep would
require about 81 successful runs (roughly 40 hours); this is an estimate, not a freshness
or coverage guarantee. Reassess the cap only after measuring API behaviour and rate limits.
The cursor table is added by Alembic revision `0006_source_discovery_cursors`.

The read-only agent route `GET /api/v1/opportunities` returns the current structured
catalog only after a separate `REDISTRIBUTE_CONTENT` approval for the exact tuple
`OFFICIAL_API` / `application/json` / `opportunity_discovery`. This is a separate
governance decision from permission to store or analyze source metadata. Without it the
route returns HTTP 403. The route is intended for the authenticated EventLink backend
proxy; do not expose the agent service port beyond the local host/private service network.
The EventLink client must never call Grants.gov directly or receive the full synopsis
text or attachments through this catalog route.

Any EventLink user-facing screen that displays content obtained through this API must
prominently show this exact notice: “This product uses the Grants.gov API but is not
endorsed or certified by the U.S. Department of Health and Human Services.” Grants.gov
content must not be presented as endorsed by HHS, materially modified while attributed
to HHS, or redistributed outside the approved scope. Verify foreign-candidate eligibility
against each original notice; the existence of an API listing does not make a grant
available to applicants outside its stated eligibility rules.

### Optional EventLink service token for the catalog

The API accepts an optional high-entropy Bearer token from `OPPORTUNITY_CATALOG_SERVICE_TOKEN`. Both EventLink consumers now send the corresponding `Authorization: Bearer` header whenever their shared `OPPORTUNITY_AGENT_SERVICE_TOKEN` setting is non-empty:

- EventLink `GET /opportunities` proxy (`backend/app/routes/opportunity_routes.py`).
- Akin's `opportunity_catalog.list` tool (`backend/app/services/agent_service.py`).

The two code paths and their tests are ready, but **the shared token has not been activated in the current local stack**. Both environment variables remain empty. When activation is explicitly scheduled, generate a random value with `python3 -c 'import secrets; print(secrets.token_urlsafe(48))'`, store the same value in the private Agent environment as `OPPORTUNITY_CATALOG_SERVICE_TOKEN` and in EventLink's private environment as `OPPORTUNITY_AGENT_SERVICE_TOKEN`, then recreate only the two API services in a coordinated rollout. Never commit the value, paste it into messages, or print it in CI logs. The Agent accepts 32–512 ASCII characters without whitespace. Once enabled, missing or incorrect Bearer credentials receive HTTP 401.

Use TLS and a private network; rotate the same value on both services in a coordinated rollout. See `docs/integration/eventlink-current-contract.md` for the current code and runtime status.

### API-only code deployment without a database migration

For a code change confined to the HTTP API, when no schema migration or worker/scheduler code change is required, rebuild the shared image and recreate only the API container:

```bash
docker compose build api
docker compose up -d --no-deps --force-recreate api
docker compose ps
curl -fsS http://127.0.0.1:8100/health/ready
```

The `--no-deps` flag prevents Compose from recreating PostgreSQL, RabbitMQ, the worker, scheduler, or the one-shot migration service. Do not run `migrate` for an API-only code change when the current database revision already matches the application. Confirm readiness and exercise the changed HTTP route before considering the deployment complete.

The API, worker and scheduler share the `eventlink-opportunity-agent:local` image tag. Rebuilding it does not replace the image IDs held by already-running worker/scheduler containers; they continue running their previous image until explicitly recreated. When their code changes, follow the full application rollout procedure below and keep exactly one scheduler instance.

After changing `.env`, rebuild the shared application image, apply migrations, then recreate
only the services that run application code. Keep exactly one scheduler instance:

```bash
docker compose build migrate api worker scheduler
docker compose run --rm migrate
docker compose up -d --no-deps --force-recreate api worker
docker compose --profile automation up -d --no-deps --force-recreate scheduler
docker compose logs -f scheduler worker
```

The scheduler uses a bounded on-failure:5 restart policy so invalid source
configuration does not create an endless restart loop. With an empty source-connector
allowlist, keep the scheduler stopped; its fail-closed startup check will reject that state.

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

## Classification de pertinence

La route `GET /api/v1/opportunities` calcule à la lecture une classification déterministe versionnée à partir des seules métadonnées Grants.gov mises en cache. Aucun changement de schéma PostgreSQL n'est requis. Le résultat sépare les candidats individuels des organisations, l'éligibilité internationale des personnes de celle des organisations, et les composantes étrangères des organisations étrangères. Le champ `funding_coverage` ne déclare un financement intégral ou partiel que si le texte source l'annonce explicitement ; un montant ou l'absence de partage des coûts ne suffit pas. Les états inconnus restent `NOT_STATED`.

## Mise à niveau d'une base existante

Pour une base déjà utilisée, ne lancez pas aveuglément `docker compose up` ni une
migration depuis un processus API. La mise à niveau se fait avec le service ponctuel
`migrate`, après inspection de la révision courante et création d'une sauvegarde
restaurable :

```bash
# Construire l'image à partir du code local et lire la révision, sans écrire en base.
docker compose run --build --rm --no-deps migrate alembic current

# Créer une archive PostgreSQL custom depuis le conteneur de base.
BACKUP_DIR="${EVENTLINK_BACKUP_DIR:-./backups/postgres}"
mkdir -p "$BACKUP_DIR"
BACKUP_FILE="$BACKUP_DIR/eventlink-before-migration-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker compose exec -T postgres sh -lc \
  'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-acl' \
  > "$BACKUP_FILE"
test -s "$BACKUP_FILE"
pg_restore --list "$BACKUP_FILE" > /dev/null
sha256sum "$BACKUP_FILE"

# N'exécuter cette étape qu'après vérification de la sauvegarde et du chemin de migration.
docker compose run --rm --no-deps migrate

docker compose run --rm --no-deps migrate alembic current
```

Pour une garantie de restauration plus forte, restaurer l'archive dans une base ou un
conteneur PostgreSQL temporaire isolé, puis comparer les tables et volumes de données
critiques avant de supprimer cet environnement de vérification. Conserver l'archive et
son empreinte SHA-256 hors du dépôt Git. Le dossier `backups/` est ignoré par Git.

Le service `migrate` est ponctuel : cette commande ne recrée pas l'API, le worker ni le
scheduler déjà en cours d'exécution. Après contrôle du schéma, reconstruire et recréer
séparément les processus applicatifs seulement lorsqu'un déploiement de code est voulu.
Les migrations de ce dépôt utilisent le DDL transactionnel PostgreSQL, mais une
sauvegarde restaurable reste obligatoire avant toute modification d'une base active.
