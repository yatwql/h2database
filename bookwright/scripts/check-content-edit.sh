#!/usr/bin/env bash
# Thin wrapper over src/python/core/check_content_edit.py.
#   scripts/check-content-edit.sh            # working tree against HEAD
#   scripts/check-content-edit.sh <revision> # against another revision
set -euo pipefail
BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! . "$BOOK_DIR/scripts/_python.sh"; then
  exit 2
fi
exec "$PYTHON" "$BOOK_DIR/src/python/core/check_content_edit.py" "$@"
