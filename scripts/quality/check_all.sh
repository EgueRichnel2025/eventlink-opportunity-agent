#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
BACKEND_DIR="$REPO_ROOT/backend"

if ! command -v uv >/dev/null 2>&1; then
    printf 'Error: uv is required. Run scripts/development/install_dev.sh first.\n' >&2
    exit 1
fi

cd "$BACKEND_DIR"

printf '\n==> Checking the dependency lock\n'
uv lock --check

printf '\n==> Ruff lint\n'
uv run --no-sync ruff check src tests

printf '\n==> Ruff format\n'
uv run --no-sync ruff format --check src tests

printf '\n==> Pyright strict type checking\n'
uv run --no-sync pyright

printf '\n==> Validating Alembic template and offline migration DDL\n'
migration_check_dir="$(mktemp -d)"
trap 'rm -rf "$migration_check_dir"' EXIT

UV_LINK_MODE=copy uv run --no-sync python - <<'PYTHON'
from pathlib import Path
from mako.template import Template

template = Path("migrations/script.py.mako")
for parent in (None, "previous_revision", ("first_parent", "second_parent")):
    rendered = Template(filename=str(template)).render(
        message="quality check",
        up_revision="quality_revision",
        down_revision=parent,
        create_date="2026-12-14",
        branch_labels=None,
        depends_on=None,
        upgrades="pass",
        downgrades="pass",
    )
    assert "Revision ID: quality_revision" in rendered
    assert "${" not in rendered
PYTHON

migration_url='postgresql+psycopg://offline:offline@127.0.0.1/offline_db'
EVENTLINK_DATABASE_URL="$migration_url" UV_LINK_MODE=copy uv run --no-sync \
    alembic -c alembic.ini upgrade head --sql > "$migration_check_dir/upgrade.sql"
EVENTLINK_DATABASE_URL="$migration_url" UV_LINK_MODE=copy uv run --no-sync \
    alembic -c alembic.ini downgrade head:base --sql \
    > "$migration_check_dir/downgrade.sql"

grep -q 'CREATE TABLE match_candidates' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE opportunity_match_evaluations' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE opportunity_match_resolution_cases' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE opportunity_match_resolution_case_revisions' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE match_resolution_evidence_changes' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE match_resolution_acquisition_attempts' "$migration_check_dir/upgrade.sql"
grep -q 'ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(128)' "$migration_check_dir/upgrade.sql"
grep -q 'SOURCE_AUTOMATION_MATCH_RESOLUTION_INTERVAL_SECONDS' "$REPO_ROOT/compose.yaml"
grep -q 'SOURCE_AUTOMATION_MATCH_RESOLUTION_LIMIT' "$REPO_ROOT/compose.yaml"
grep -q 'SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_INTERVAL_SECONDS' "$REPO_ROOT/compose.yaml"
grep -q 'SOURCE_AUTOMATION_MATCH_RESOLUTION_ACQUISITION_LIMIT' "$REPO_ROOT/compose.yaml"
grep -q 'SOURCE_AUTOMATION_DISCOVERY_PURPOSE' "$REPO_ROOT/compose.yaml"
grep -q 'SOURCE_AUTOMATION_MISFIRE_GRACE_SECONDS' "$REPO_ROOT/compose.yaml"
grep -q "ready_for_reevaluation" "$migration_check_dir/upgrade.sql"
grep -q "evidence_changed" "$migration_check_dir/upgrade.sql"
grep -q "reevaluation_deferred" "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE opportunity_match_decisions' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE cannot_link_constraints' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE cannot_link_constraint_revisions' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE source_items' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE source_item_versions' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE source_item_observations' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE source_item_deduplication_decisions' "$migration_check_dir/upgrade.sql"
grep -q 'fk_source_item_deduplication_source_version' "$migration_check_dir/upgrade.sql"
grep -q 'fk_source_item_deduplication_validation_assessment' "$migration_check_dir/upgrade.sql"
grep -q 'fk_source_item_deduplication_target_version' "$migration_check_dir/upgrade.sql"
grep -q 'uq_source_item_deduplication_evaluation_key' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE source_authorizations' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE source_authorization_versions' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE source_operational_states' "$migration_check_dir/upgrade.sql"
grep -q 'fk_source_operational_states_source' "$migration_check_dir/upgrade.sql"
grep -q 'ck_source_operational_states_status' "$migration_check_dir/upgrade.sql"
grep -q 'fk_source_authorizations_current_version' "$migration_check_dir/upgrade.sql"
grep -q 'uq_source_authorization_versions_version_status' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE canonical_opportunities' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE canonical_opportunity_versions' "$migration_check_dir/upgrade.sql"
grep -q 'CREATE TABLE canonical_opportunity_source_links' "$migration_check_dir/upgrade.sql"
grep -q 'fk_match_candidates_source_item_version' "$migration_check_dir/upgrade.sql"
grep -q 'fk_match_decisions_opportunity_a' "$migration_check_dir/upgrade.sql"
grep -q 'fk_match_resolution_cases_current_evaluation' "$migration_check_dir/upgrade.sql"
grep -q 'uq_match_resolution_cases_candidate_pair' "$migration_check_dir/upgrade.sql"
grep -q 'uq_match_resolution_case_revisions_case_revision' "$migration_check_dir/upgrade.sql"
grep -q 'uq_cannot_link_constraints_active_pair' "$migration_check_dir/upgrade.sql"
grep -q 'DROP TABLE match_candidates' "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE opportunity_match_resolution_case_revisions' "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE opportunity_match_resolution_cases' "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE match_resolution_evidence_changes' "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE match_resolution_acquisition_attempts' "$migration_check_dir/downgrade.sql"
grep -q "SET status = 'waiting_for_evidence'" "$migration_check_dir/downgrade.sql"
grep -q "event_type = 'evidence_refreshed'" "$migration_check_dir/downgrade.sql"
grep -q "SET event_type = 'evidence_changed'" "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE opportunity_match_evaluations' "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE source_operational_states' "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE source_authorization_versions' "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE source_authorizations' "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE source_item_observations' "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE source_item_deduplication_decisions' "$migration_check_dir/downgrade.sql"
grep -q 'DROP TABLE source_items' "$migration_check_dir/downgrade.sql"

printf '\n==> Pytest with coverage\n'
# Disable ambient system plugins (e.g. ROS) and load only project-owned plugins.
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --no-sync pytest \
    -p pytest_cov \
    -p pytest_asyncio.plugin \
    -q \
    --cov=opportunity_agent \
    --cov-report=term-missing

printf '\nAll backend quality checks passed.\n'
