#!/usr/bin/env bash
# Thin wrapper over src/python/core/bootstrap.py (run it with the system interpreter,
# because it creates bookwright/.venv).
#   scripts/bootstrap.sh [--dev] [--check] [--with-epubcheck] [--dry-run]
set -euo pipefail
BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1 && [ ! -x "$PYTHON" ]; then
  echo "error: python not found ($PYTHON); set PYTHON=/path/to/python" >&2
  exit 2
fi
exec "$PYTHON" "$BOOK_DIR/src/python/core/bootstrap.py" "$@"
