#!/usr/bin/env bash
# Thin wrapper over src/python/core/check_book.py (build, then content gates).
#   scripts/check-book.sh              # build, then the content category
#   scripts/check-book.sh --no-build   # judge what is already merged
set -euo pipefail
BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! . "$BOOK_DIR/scripts/_python.sh"; then
  exit 2
fi
exec "$PYTHON" "$BOOK_DIR/src/python/core/check_book.py" "$@"
