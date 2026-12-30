# Opportunity Agent observability profile

The observability stack is opt-in. No service is started or recreated by adding these files.

## Enable trace export

Set the following non-secret endpoint in the local `.env` file when you are ready to enable the Collector:

```dotenv
OBSERVABILITY_OTLP_ENDPOINT=http://otel-collector:4318
OBSERVABILITY_DEPLOYMENT_ENVIRONMENT=production
```

Then start the stack explicitly (include `automation` only when the Scheduler is intended to run):

```bash
docker compose --profile observability up -d
# Or, when scheduled discovery is also intended:
docker compose --profile observability --profile automation up -d
```

API, Dramatiq worker and Scheduler share the OTLP/HTTP endpoint setting. Blank endpoint values disable exporting while preserving local span creation. Collector and Jaeger ports remain inside the Compose network; only the Prometheus and Jaeger user interfaces are bound to loopback.

## Local interfaces

- Prometheus: `http://127.0.0.1:9090` (15-second scrape interval, 15-day / 2-GB TSDB retention).
- Alertmanager: `http://127.0.0.1:9093` (receives Prometheus alerts; local UI is loopback-bound).
- Jaeger: `http://127.0.0.1:16686` (Badger trace retention of 168 hours / 7 days).
- Grafana: `http://127.0.0.1:3000` (provisioned read-only overview dashboard; anonymous Viewer access is restricted to the loopback-bound local interface).
- API metrics: `/metrics`, collected internally by Prometheus.
- RabbitMQ metrics: built-in `rabbitmq_prometheus` plugin on `rabbitmq:15692/metrics`; only aggregated node/queue counters are scraped.
- Worker/Scheduler liveness: per-process PostgreSQL heartbeat; Docker healthchecks require 2 live worker processes and 1 Scheduler process (the Scheduler remains profile-gated).
- PostgreSQL pool metrics: API pool configured size, checked-in/out and overflow are exported from `/metrics`.

## Trace sampling

The Collector Contrib pipeline keeps all error traces, traces lasting at least 3 seconds, and a 10% probabilistic baseline. It waits 10 seconds before a tail-sampling decision. A single Collector instance is used so all spans for one trace reach the same tail sampler. If the Collector is scaled later, trace-ID-aware routing must be introduced before multiple tail-sampling instances.

The Collector has a 256-MiB memory limit with a 64-MiB spike allowance and runs in a 512-MiB container. Prometheus is capped at 512 MiB and 0.5 CPU with a 15-day / 2-GB TSDB retention. Jaeger is capped at 1 GiB (Go memory target 768 MiB) and 0.5 CPU; its healthcheck must pass before the Collector starts. Jaeger Badger data is persisted in a named volume. A short-lived initialization container assigns the volume directory to Jaeger's non-root UID 10001 before Jaeger starts.

## Alerts and their current limits

`alerts.yml` contains seven baseline rules: API scrape unavailable, Job History PostgreSQL unavailable, queued/waiting job age above 15 minutes, HTTP 5xx ratio above 5% with sufficient traffic, missing worker heartbeats, RabbitMQ ready backlog above 1,000 messages, and API PostgreSQL pool utilization above 90%. They are provisional thresholds and require calibration against real operating traffic. Prometheus forwards firing alerts to Alertmanager. The default `alertmanager.yml` intentionally uses a receiver with no integrations: alerts can be inspected and silenced in its local UI, but no notification is delivered until a private configuration defines a real receiver. Alertmanager 0.35.1 runs as its image's non-root `nobody` user; the one-shot data initializer prepares the named volume with UID/GID 65534 before startup. `alertmanager.webhook.example.yml` shows the webhook shape with a deliberately non-routable `.invalid` placeholder. To enable it, copy the example to a file outside Git, replace the endpoint with the actual approved destination, and set `ALERTMANAGER_CONFIG_PATH` in the local `.env` to that private file. Never commit webhook URLs, mail credentials or tokens. `ALERTMANAGER_CONFIG_PATH` defaults to the no-delivery configuration, so no false delivery is claimed.

The RabbitMQ exporter is enabled through the versioned `infrastructure/rabbitmq/enabled_plugins` file; applying this file requires the normal RabbitMQ container recreation because plugin configuration is read at startup. Worker and Scheduler heartbeat rows contain an opaque process UUID, role/service, PID and timestamps only; stopped or stale rows are pruned after 30 days. Docker healthchecks query only the corresponding role/service and require a heartbeat newer than 60 seconds.

The Job History event log remains append-only. A copy-only archive exporter, offline verifier and additive restore command are available; automated purge is deliberately unavailable until backup recovery and administrative deletion safeguards have been tested. Do not treat the 30-day process-heartbeat cleanup as a Job History retention policy. Grafana OSS `13.4.1` is provisioned with the Prometheus and Jaeger datasources and a 13-panel `Opportunity Agent — Operations Overview` dashboard. It covers API request rate and p95 latency, 5xx ratio, Job History backlog and run statuses, worker/Scheduler heartbeats, RabbitMQ ready/unacked/consumer counts, PostgreSQL pool utilization and database availability. The Grafana UI is loopback-bound and anonymous access is Viewer-only; login form, basic auth, sign-up and embedding are disabled. Dashboard and datasource files are read-only mounts. Alertmanager receives Prometheus rules; its default receiver intentionally sends no notifications until a private delivery config is supplied. Prometheus TSDB, Jaeger Badger and Grafana metadata use independent named volumes. Retention and storage limits should be reviewed before production-scale operation. The `observability` profile is not enabled by default.


## Job History archive export

The copy-only exporter is available at `backend/scripts/archive_job_history.py`. It selects only terminal jobs older than the requested exclusive UTC cutoff, uses a read-only repeatable-read snapshot, refuses incomplete event sequences, and exports the full `job_runs` projection plus all ordered `job_execution_events` to a versioned gzip JSONL bundle. Each bundle contains a manifest, SHA-256, row counts, and a resume cursor. Export batches are bounded (default 500, maximum 5,000) and idempotent; the output directory and files are restricted to mode 0700/0600.

Run it from the backend project with `EVENTLINK_DATABASE_URL` available in the environment and an encrypted destination outside the Git repository:

```bash
cd backend
uv run python scripts/archive_job_history.py \
  --before 2026-10-01T00:00:00Z \
  --output-dir /path/to/encrypted/off-repository/backups \
  --limit 500
```

The command prints `next_cursor` after each non-empty batch. Continue with `--after-finished-at <cursor.finished_at> --after-job-id <cursor.job_id>` until the returned cursor is null. Verify any completed bundle offline with:

```bash
uv run python scripts/verify_job_history_archive.py /path/to/job-history-archives/<bundle-directory>
```

Verification checks the archive format/version, SHA-256, manifest counts, unique identifiers, record types, presence of each parent run, terminal status and complete event sequences. Restore is also available through `backend/scripts/restore_job_history_archive.py`. Without `--apply`, it only verifies the bundle. With `--apply`, it requires `EVENTLINK_RESTORE_DATABASE_URL` to point to a database whose name ends in `_restore` or `_restore_test`; it inserts records only, treats exact existing records as idempotent, and aborts on any conflicting identifier/sequence or missing parent. The target database must already be migrated to the expected schema. A dedicated PostgreSQL restore drill is covered by an opt-in integration test; no source rows are deleted by export or restore. The database purge remains deliberately unavailable until restore drills, backup recovery and a separate controlled administrative deletion path have been completed and verified. The destination must provide encryption at rest and independent backup; filesystem mode restrictions alone are not encryption. Alertmanager's Compose healthcheck and `/‐/ready` endpoint were smoke-tested against an isolated bridge network; the `observability` profile itself remains opt-in and was not started.

Verify an archive first, then perform a restore drill only against an isolated database:

```bash
cd backend
uv run python scripts/restore_job_history_archive.py /path/to/job-history-archives/<bundle-directory>
EVENTLINK_RESTORE_DATABASE_URL='postgresql+psycopg://.../opportunity_agent_restore' \
  uv run python scripts/restore_job_history_archive.py \
  /path/to/job-history-archives/<bundle-directory> --apply
```
