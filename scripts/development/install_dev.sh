#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
BACKEND_DIR="$REPO_ROOT/backend"

if ! command -v uv >/dev/null 2>&1; then
    printf 'Error: uv is required. Install uv before continuing.\n' >&2
    exit 1
fi

printf '==> Installing the project Python runtime (3.14.11)\n'
uv python install 3.14.11

printf '==> Synchronizing locked backend dependencies\n'
uv sync --project "$BACKEND_DIR" --locked

printf '==> Validating the selected interpreter\n'
(
    cd "$BACKEND_DIR"
    uv run --no-sync python --version
)

printf 'Development environment is ready.\n'
