#!/usr/bin/env bash
# Thin wrapper over src/python/core/install_hooks.py (git core.hooksPath = .githooks).
#   scripts/install-hooks.sh          # install
#   scripts/install-hooks.sh --print  # show what would be configured
set -euo pipefail
BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! . "$BOOK_DIR/scripts/_python.sh"; then
  exit 2
fi
exec "$PYTHON" "$BOOK_DIR/src/python/core/install_hooks.py" "$@"
