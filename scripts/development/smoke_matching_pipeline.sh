#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
cd "$REPO_ROOT"

SMOKE_DATABASE_NAME="$(printenv EVENTLINK_MATCHING_SMOKE_DATABASE_NAME || printf 'eventlink_matching_smoke_test')"
IMAGE_TAG="eventlink-opportunity-agent:matching-smoke"
DATABASE_USER="eventlink_matching_smoke_$(date +%s)_$$"
DATABASE_PASSWORD="$(openssl rand -hex 24)"
DATABASE_CREATED=0

if [[ ! "$SMOKE_DATABASE_NAME" =~ ^[a-zA-Z0-9_]+_test$ ]]; then
    printf 'Refusing unsafe smoke database name: expected a database ending in _test.\n' >&2
    exit 1
fi
for command in docker openssl python3; do
    if ! command -v "$command" >/dev/null 2>&1; then
        printf 'Error: %s is required.\n' "$command" >&2
        exit 1
    fi
done

WORKER_CONTAINER="$(docker compose ps -q worker)"
POSTGRES_CONTAINER="$(docker compose ps -q postgres)"
if [[ -z "$WORKER_CONTAINER" || -z "$POSTGRES_CONTAINER" ]]; then
    printf 'Start the Compose worker and PostgreSQL services before this smoke test.\n' >&2
    exit 1
fi
ACTIVE_DATABASE_NAME="$(docker exec "$WORKER_CONTAINER" python -c \
    'import os; from sqlalchemy.engine import make_url; print(make_url(os.environ["EVENTLINK_DATABASE_URL"]).database)')"
if [[ "$SMOKE_DATABASE_NAME" == "$ACTIVE_DATABASE_NAME" ]]; then
    printf 'Refusing to run the matching pipeline against the active database.\n' >&2
    exit 1
fi

POSTGRES_ADMIN="$(docker exec "$POSTGRES_CONTAINER" printenv POSTGRES_USER)"
POSTGRES_PASSWORD="$(docker exec "$POSTGRES_CONTAINER" printenv POSTGRES_PASSWORD)"
EXISTING_DATABASE="$(docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" \
    -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname = '$SMOKE_DATABASE_NAME'")"
if [[ "$EXISTING_DATABASE" == "1" ]]; then
    printf 'Refusing to overwrite existing database %s.\n' "$SMOKE_DATABASE_NAME" >&2
    exit 1
fi

NETWORK="$(docker inspect -f '{{range $name, $cfg := .NetworkSettings.Networks}}{{println $name}}{{end}}' \
    "$WORKER_CONTAINER" | head -n 1)"
if [[ -z "$NETWORK" ]]; then
    printf 'Could not determine the private Compose network.\n' >&2
    exit 1
fi

url_encode() {
    python3 -c 'import sys; from urllib.parse import quote; print(quote(sys.stdin.read().rstrip("\n"), safe=""))'
}
POSTGRES_PASSWORD_ENCODED="$(printf '%s' "$POSTGRES_PASSWORD" | url_encode)"
DATABASE_PASSWORD_ENCODED="$(printf '%s' "$DATABASE_PASSWORD" | url_encode)"
ADMIN_DATABASE_URL="postgresql+psycopg://$POSTGRES_ADMIN:$POSTGRES_PASSWORD_ENCODED@postgres:5432/$SMOKE_DATABASE_NAME"
APP_DATABASE_URL="postgresql+psycopg://$DATABASE_USER:$DATABASE_PASSWORD_ENCODED@postgres:5432/$SMOKE_DATABASE_NAME"

cleanup() {
    if [[ "$DATABASE_CREATED" == "1" ]]; then
        docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" -d postgres \
            -v ON_ERROR_STOP=1 \
            -c "DROP DATABASE IF EXISTS $SMOKE_DATABASE_NAME WITH (FORCE)" \
            >/dev/null 2>&1 || true
        docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" -d postgres \
            -v ON_ERROR_STOP=1 \
            -c "DROP ROLE IF EXISTS $DATABASE_USER" >/dev/null 2>&1 || true
    fi
    docker image rm "$IMAGE_TAG" >/dev/null 2>&1 || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Building an isolated image from the current repository source...\n'
docker build -q -t "$IMAGE_TAG" -f backend/Dockerfile . >/dev/null

printf 'Creating a fresh disposable PostgreSQL database...\n'
docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" -d postgres \
    -v ON_ERROR_STOP=1 \
    -c "CREATE ROLE $DATABASE_USER LOGIN PASSWORD '$DATABASE_PASSWORD'" \
    >/dev/null
docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" -d postgres \
    -v ON_ERROR_STOP=1 \
    -c "CREATE DATABASE $SMOKE_DATABASE_NAME OWNER $DATABASE_USER TEMPLATE template0" \
    >/dev/null
DATABASE_CREATED=1

printf 'Applying repository migrations to the disposable database...\n'
docker run --rm --network "$NETWORK" \
    -e EVENTLINK_DATABASE_URL="$ADMIN_DATABASE_URL" \
    --entrypoint /app/.venv/bin/alembic "$IMAGE_TAG" \
    -c alembic.ini upgrade head

docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_ADMIN" -d "$SMOKE_DATABASE_NAME" \
    -v ON_ERROR_STOP=1 \
    -c "GRANT USAGE ON SCHEMA public TO $DATABASE_USER; GRANT ALL ON ALL TABLES IN SCHEMA public TO $DATABASE_USER; GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO $DATABASE_USER;" \
    >/dev/null

printf 'Running the complete synthetic matching lifecycle...\n'
docker run --rm --network "$NETWORK" \
    -v "$REPO_ROOT:/workspace:ro" \
    -w /workspace \
    -e EVENTLINK_DATABASE_URL="$APP_DATABASE_URL" \
    -e EVENTLINK_ACTIVE_DATABASE_NAME="$ACTIVE_DATABASE_NAME" \
    -e EVENTLINK_SMOKE_MUTATING=1 \
    --entrypoint /app/.venv/bin/python "$IMAGE_TAG" \
    /workspace/scripts/development/smoke_matching_pipeline.py

printf '\nThe matching pipeline smoke test passed.\n'
printf 'The temporary database, database role and image will now be removed.\n'
