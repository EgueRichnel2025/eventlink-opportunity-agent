#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
BACKEND_DIR="$REPO_ROOT/backend"

if ! command -v uv >/dev/null 2>&1; then
    printf 'Error: uv is required. Install uv before continuing.\n' >&2
    exit 1
fi

uv_version="$(uv --version | awk '{print $2}')"
if [[ ! "$uv_version" =~ ^([0-9]+)\.([0-9]+)\.([0-9]+) ]]; then
    printf 'Error: unable to parse uv version: %s\n' "$uv_version" >&2
    exit 1
fi
uv_major="${BASH_REMATCH[1]}"
uv_minor="${BASH_REMATCH[2]}"
uv_patch="${BASH_REMATCH[3]}"
if (( 10#$uv_major == 0 && (10#$uv_minor < 13 || (10#$uv_minor == 13 && 10#$uv_patch < 15)) )); then
    printf 'Error: uv >= 0.13.15 is required; found %s.\n' "$uv_version" >&2
    exit 1
fi

printf '==> Using uv %s\n' "$uv_version"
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
