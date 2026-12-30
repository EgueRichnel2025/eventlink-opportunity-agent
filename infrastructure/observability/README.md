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

`alerts.yml` contains seven baseline rules: API scrape unavailable, Job History PostgreSQL unavailable, queued/waiting job age above 15 minutes, HTTP 5xx ratio above 5% with sufficient traffic, missing worker heartbeats, RabbitMQ ready backlog above 1,000 messages, and API PostgreSQL pool utilization above 90%. They are provisional thresholds and require calibration against real operating traffic. There is no Alertmanager or notification channel configured yet; rules are evaluated and visible in Prometheus only.

The RabbitMQ exporter is enabled through the versioned `infrastructure/rabbitmq/enabled_plugins` file; applying this file requires the normal RabbitMQ container recreation because plugin configuration is read at startup. Worker and Scheduler heartbeat rows contain an opaque process UUID, role/service, PID and timestamps only; stopped or stale rows are pruned after 30 days. Docker healthchecks query only the corresponding role/service and require a heartbeat newer than 60 seconds.

The Job History event log remains append-only and has no automated archive/purge routine yet. Do not treat the 30-day process-heartbeat cleanup as a Job History retention policy. Grafana OSS `13.4.1` is provisioned with the Prometheus and Jaeger datasources and a 13-panel `Opportunity Agent — Operations Overview` dashboard. It covers API request rate and p95 latency, 5xx ratio, Job History backlog and run statuses, worker/Scheduler heartbeats, RabbitMQ ready/unacked/consumer counts, PostgreSQL pool utilization and database availability. The Grafana UI is loopback-bound and anonymous access is Viewer-only; login form, basic auth, sign-up and embedding are disabled. Dashboard and datasource files are read-only mounts. Alertmanager delivery is not configured; Prometheus rules remain visible in Prometheus but do not send notifications. Prometheus TSDB, Jaeger Badger and Grafana metadata use independent named volumes. Retention and storage limits should be reviewed before production-scale operation. The `observability` profile is not enabled by default.
