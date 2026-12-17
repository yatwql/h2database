#!/usr/bin/env bash
# Launch the books toolchain (Linux/macOS).
#
#   bookwright/scripts/launch.sh                 # TUI
#   bookwright/scripts/launch.sh cli status      # CLI passthrough
#   bookwright/scripts/launch.sh web --port 8080 # Web console
#
# Requires python3 on PATH. No business logic here: it only locates the
# interpreter and forwards to bookwright/src/python/app/*.py.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$SCRIPT_DIR/../src/python/app"
# One resolution rule for every wrapper: see `scripts/_python.sh`.
if ! . "$SCRIPT_DIR/_python.sh"; then
  exit 2
fi

channel="${1:-tui}"
shift || true

if [ -z "${BOOK_ROOT:-}" ]; then
  PICK="$SCRIPT_DIR/../src/python/app/book_pick.py"
  BOOK_CHOICE="$("$PYTHON" "$PICK" "$SCRIPT_DIR/.." "$@")" || exit $?
  if [ -n "$BOOK_CHOICE" ]; then
    export BOOK_ROOT="$BOOK_CHOICE"
  fi
fi

case "$channel" in
  cli|tui|web)
    exec "$PYTHON" "$APP_DIR/$channel.py" "$@"
    ;;
  *)
    echo "usage: launch.sh [cli|tui|web] [args...]" >&2
    exit 2
    ;;
esac
