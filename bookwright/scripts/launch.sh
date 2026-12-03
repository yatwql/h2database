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
# Prefer the project virtualenv created by bootstrap.sh, then $PYTHON, then python3.
if [ -z "${PYTHON:-}" ] && [ -x "$SCRIPT_DIR/../.venv/bin/python" ]; then
  PYTHON="$SCRIPT_DIR/../.venv/bin/python"
fi
PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "error: $PYTHON not found (run bookwright/scripts/bootstrap.sh or set PYTHON)" >&2
  exit 2
fi

channel="${1:-tui}"
shift || true

case "$channel" in
  cli|tui|web)
    exec "$PYTHON" "$APP_DIR/$channel.py" "$@"
    ;;
  *)
    echo "usage: launch.sh [cli|tui|web] [args...]" >&2
    exit 2
    ;;
esac
