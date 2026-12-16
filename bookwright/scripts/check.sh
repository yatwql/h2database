#!/usr/bin/env bash
# Local gate runner, mirroring CI (.github/workflows/bookwright.yml). Thin wrapper:
# the orchestration lives in check_runner.py, so local and CI share one place.
#
#   scripts/check.sh docs|manuscript|config|tests|code   domain-scoped tiers
#   scripts/check.sh quick     only what the working-tree diff can break
#   scripts/check.sh p0        commit gate: lint + structural gates + unit suite
#   scripts/check.sh p1        merge gate: every gate + unit suite
#   scripts/check.sh p2        release gate: P1 + slow suite + deliver
#   --json for machine-readable output; scripts/check.ps1 is the Windows twin
set -euo pipefail
TIER="${1:-p0}"
shift || true
BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! . "$BOOK_DIR/scripts/_python.sh"; then
  exit 2
fi
exec "$PYTHON" "$BOOK_DIR/src/python/check_runner.py" --mode "$TIER" "$@"
