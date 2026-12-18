#!/usr/bin/env bash
# Thin wrapper over src/python/ingest/realtree.py (snapshot / diff a real-tree digest).
set -euo pipefail
BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! . "$BOOK_DIR/scripts/_python.sh"; then
  exit 2
fi
exec "$PYTHON" "$BOOK_DIR/src/python/ingest/realtree.py" "$@"
