#!/usr/bin/env bash
# Run the chapter supervisor: loop -> stall digest -> pi agent repair -> restart.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/_python.sh"
exec "$PYTHON" "$HERE/../src/python/core/chapter_supervisor.py" "$@"
