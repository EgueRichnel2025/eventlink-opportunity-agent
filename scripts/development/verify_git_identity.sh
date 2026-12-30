#!/usr/bin/env bash
set -euo pipefail

expected='Richnel EGUE <richnelegue@gmail.com>'
for kind in AUTHOR COMMITTER; do
  ident="$(git var "GIT_${kind}_IDENT")"
  actual="$(printf '%s\n' "$ident" | sed -E 's/ [0-9]+ [+-][0-9]{4}$//')"
  if [[ "$actual" != "$expected" ]]; then
    printf 'Refusing commit: GIT_%s_IDENT is %s; expected %s\n' "$kind" "$actual" "$expected" >&2
    exit 1
  fi
done
printf 'Commit identity verified: %s\n' "$expected"
