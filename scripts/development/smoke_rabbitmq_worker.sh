#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
cd "$REPO_ROOT"

SMOKE_DATABASE_NAME="${EVENTLINK_SMOKE_DATABASE_NAME:-eventlink_upgrade_test}"
IMAGE_TAG="eventlink-opportunity-agent:smoke"
SMOKE_WORKER_CONTAINER="eventlink-rabbitmq-smoke-worker"

if [[ ! "$SMOKE_DATABASE_NAME" =~ ^[a-zA-Z0-9_]+_test$ ]]; then
    printf 'Refusing unsafe smoke database name: expected a database ending in _test.\n' >&2
    exit 1
fi

for command in docker openssl; do
    if ! command -v "$command" >/dev/null 2>&1; then
        printf 'Error: %s is required.\n' "$command" >&2
        exit 1
    fi
done

WORKER_CONTAINER="$(docker compose ps -q worker)"
RABBIT_CONTAINER="$(docker compose ps -q rabbitmq)"
POSTGRES_CONTAINER="$(docker compose ps -q postgres)"
if [[ -z "$WORKER_CONTAINER" || -z "$RABBIT_CONTAINER" || -z "$POSTGRES_CONTAINER" ]]; then
    printf 'Start the Compose worker, RabbitMQ and PostgreSQL services before this smoke test.\n' >&2
    exit 1
fi

ACTIVE_DATABASE_NAME="$(docker exec "$WORKER_CONTAINER" python -c \
    'import os; from sqlalchemy.engine import make_url; print(make_url(os.environ["EVENTLINK_DATABASE_URL"]).database)')"
if [[ "$SMOKE_DATABASE_NAME" == "$ACTIVE_DATABASE_NAME" ]]; then
    printf 'Refusing to run a worker smoke test against the active database.\n' >&2
    exit 1
fi
if docker container inspect "$SMOKE_WORKER_CONTAINER" >/dev/null 2>&1; then
    printf 'Refusing to replace an existing container named %s.\n' \
        "$SMOKE_WORKER_CONTAINER" >&2
    exit 1
fi

POSTGRES_ADMIN="$(docker exec "$POSTGRES_CONTAINER" printenv POSTGRES_USER)"
DATABASE_METADATA="$(docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" \
    -d "$SMOKE_DATABASE_NAME" -Atc \
    "SELECT (SELECT version_num FROM alembic_version), (SELECT count(*) FROM opportunity_match_resolution_cases)")"
DATABASE_REVISION="${DATABASE_METADATA%%|*}"
CASE_COUNT="${DATABASE_METADATA##*|}"
if [[ "$DATABASE_REVISION" != "0020_match_resolution_acquisition_rotation" ]]; then
    printf 'Smoke database must be at revision 0020; found %s.\n' "$DATABASE_REVISION" >&2
    exit 1
fi
if [[ "$CASE_COUNT" != "0" ]]; then
    printf 'Smoke database contains %s identity cases; refusing to process existing cases.\n' \
        "$CASE_COUNT" >&2
    exit 1
fi

NETWORK="$(docker inspect -f '{{range $name, $cfg := .NetworkSettings.Networks}}{{println $name}}{{end}}' \
    "$WORKER_CONTAINER" | head -n 1)"
if [[ -z "$NETWORK" ]]; then
    printf 'Could not determine the private Compose network.\n' >&2
    exit 1
fi

VHOST="eventlink-smoke-$(date +%s)-$$"
RABBIT_USER="eventlink_smoke_$(date +%s)_$$"
DATABASE_USER="eventlink_smoke_db_$(date +%s)_$$"
RABBIT_PASSWORD="$(openssl rand -hex 24)"
DATABASE_PASSWORD="$(openssl rand -hex 24)"
RABBIT_URL="amqp://${RABBIT_USER}:${RABBIT_PASSWORD}@rabbitmq:5672/${VHOST}"
DATABASE_URL="postgresql+psycopg://${DATABASE_USER}:${DATABASE_PASSWORD}@postgres:5432/${SMOKE_DATABASE_NAME}"

cleanup() {
    docker rm -f "$SMOKE_WORKER_CONTAINER" >/dev/null 2>&1 || true
    docker image rm "$IMAGE_TAG" >/dev/null 2>&1 || true
    docker exec "$RABBIT_CONTAINER" rabbitmqctl delete_user "$RABBIT_USER" \
        >/dev/null 2>&1 || true
    docker exec "$RABBIT_CONTAINER" rabbitmqctl delete_vhost "$VHOST" \
        >/dev/null 2>&1 || true
    docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" -d "$SMOKE_DATABASE_NAME" \
        -v ON_ERROR_STOP=1 -c "DROP OWNED BY ${DATABASE_USER}" >/dev/null 2>&1 || true
    docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" -d postgres \
        -v ON_ERROR_STOP=1 -c "DROP ROLE IF EXISTS ${DATABASE_USER}" >/dev/null 2>&1 || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Building an isolated image from the current repository source...\n'
docker build -q -t "$IMAGE_TAG" -f backend/Dockerfile . >/dev/null

printf 'Creating temporary RabbitMQ and test-database credentials...\n'
docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" -d postgres \
    -v ON_ERROR_STOP=1 \
    -c "CREATE ROLE ${DATABASE_USER} LOGIN PASSWORD '${DATABASE_PASSWORD}'; GRANT CONNECT ON DATABASE ${SMOKE_DATABASE_NAME} TO ${DATABASE_USER};" \
    >/dev/null
docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" -d "$SMOKE_DATABASE_NAME" \
    -v ON_ERROR_STOP=1 \
    -c "GRANT USAGE ON SCHEMA public TO ${DATABASE_USER}; GRANT SELECT, UPDATE ON ALL TABLES IN SCHEMA public TO ${DATABASE_USER}; GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO ${DATABASE_USER};" \
    >/dev/null
docker exec "$RABBIT_CONTAINER" rabbitmqctl add_vhost "$VHOST" >/dev/null
docker exec "$RABBIT_CONTAINER" rabbitmqctl add_user "$RABBIT_USER" "$RABBIT_PASSWORD" \
    >/dev/null
docker exec "$RABBIT_CONTAINER" rabbitmqctl set_permissions -p "$VHOST" "$RABBIT_USER" \
    '.*' '.*' '.*' >/dev/null

printf 'Starting isolated Dramatiq worker...\n'
docker run -d --name "$SMOKE_WORKER_CONTAINER" --network "$NETWORK" \
    -e EVENTLINK_DATABASE_URL="$DATABASE_URL" \
    -e RABBITMQ_URL="$RABBIT_URL" \
    --entrypoint /app/.venv/bin/dramatiq "$IMAGE_TAG" \
    opportunity_agent.messaging.worker --processes 1 --threads 1 >/dev/null

WORKER_LOGS=""
for _ in $(seq 1 15); do
    WORKER_LOGS="$(docker logs "$SMOKE_WORKER_CONTAINER" 2>&1 || true)"
    if printf '%s' "$WORKER_LOGS" | grep -q 'Worker process is ready for action'; then
        break
    fi
    sleep 1
done
if ! printf '%s' "$WORKER_LOGS" | grep -q 'Worker process is ready for action'; then
    printf '%s\n' "$WORKER_LOGS" >&2
    printf 'The isolated Dramatiq worker did not become ready.\n' >&2
    exit 1
fi
if printf '%s' "$WORKER_LOGS" | grep -Eq 'CRITICAL|ERROR|Traceback'; then
    printf '%s\n' "$WORKER_LOGS" >&2
    printf 'The worker reported an error during startup.\n' >&2
    exit 1
fi

QUEUE_STATE="$(docker exec "$RABBIT_CONTAINER" rabbitmqctl list_queues -p "$VHOST" \
    name messages_ready messages_unacknowledged 2>/dev/null)"
for queue_name in source-connectors source-connectors.DQ source-connectors.XQ; do
    if ! printf '%s\n' "$QUEUE_STATE" | grep -Fq "$queue_name"; then
        printf '%s\n' "$QUEUE_STATE" >&2
        printf 'Expected queue %s was not declared before consumption.\n' "$queue_name" >&2
        exit 1
    fi
done

printf 'Publishing one database-only identity re-evaluation task...\n'
docker run --rm --network "$NETWORK" \
    -e EVENTLINK_DATABASE_URL="$DATABASE_URL" \
    -e RABBITMQ_URL="$RABBIT_URL" \
    --entrypoint python "$IMAGE_TAG" -c \
    'from opportunity_agent.messaging.worker import reevaluate_ready_match_resolution_cases; message=reevaluate_ready_match_resolution_cases.send(1); print("Published message:", message.message_id)'

for _ in $(seq 1 20); do
    WORKER_LOGS="$(docker logs "$SMOKE_WORKER_CONTAINER" 2>&1 || true)"
    if printf '%s' "$WORKER_LOGS" | grep -q \
        'Completed scheduled evidence-ready identity case re-evaluation'; then
        break
    fi
    if printf '%s' "$WORKER_LOGS" | grep -Eq 'CRITICAL|ERROR|Traceback'; then
        printf '%s\n' "$WORKER_LOGS" >&2
        printf 'The worker reported an error while processing the task.\n' >&2
        exit 1
    fi
    sleep 1
done
if ! printf '%s' "$WORKER_LOGS" | grep -q \
    'Completed scheduled evidence-ready identity case re-evaluation'; then
    printf '%s\n' "$WORKER_LOGS" >&2
    printf 'The published task was not confirmed as completed.\n' >&2
    exit 1
fi

QUEUE_STATE="$(docker exec "$RABBIT_CONTAINER" rabbitmqctl list_queues -p "$VHOST" \
    name messages_ready messages_unacknowledged 2>/dev/null)"
if ! printf '%s\n' "$QUEUE_STATE" | awk \
    '$1 == "source-connectors" && $2 == "0" && $3 == "0" { found = 1 } END { exit !found }'; then
    printf '%s\n' "$QUEUE_STATE" >&2
    printf 'The source-connectors queue still contains an unacknowledged message.\n' >&2
    exit 1
fi

printf '\nRabbitMQ/Dramatiq worker smoke passed.\n'
printf 'Database: %s (%s); pre-existing identity cases: %s.\n' \
    "$SMOKE_DATABASE_NAME" "$DATABASE_REVISION" "$CASE_COUNT"
printf 'The primary, delayed and dead-letter queues were predeclared.\n'
printf 'Temporary worker, RabbitMQ vhost/user and PostgreSQL role will now be removed.\n'
