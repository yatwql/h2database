#!/usr/bin/env bash
# Thin wrapper over src/python/core/run_long.py (start / status / stop).
#   scripts/run-long.sh start <label> -- <command...>
#   scripts/run-long.sh status [<label>]
#   scripts/run-long.sh stop <label>
set -euo pipefail
BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! . "$BOOK_DIR/scripts/_python.sh"; then
  exit 2
fi
exec "$PYTHON" "$BOOK_DIR/src/python/core/run_long.py" "$@"
