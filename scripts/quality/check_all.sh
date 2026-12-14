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

printf '\n==> Pytest with coverage\n'
# Disable ambient system plugins (e.g. ROS) and load only project-owned plugins.
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --no-sync pytest \
    -p pytest_cov \
    -p pytest_asyncio.plugin \
    -q \
    --cov=opportunity_agent \
    --cov-report=term-missing

printf '\nAll backend quality checks passed.\n'
