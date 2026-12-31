#!/usr/bin/env bash
# Run the unattended chapter batch loop (author -> gates -> packet -> blind reviews).
# State and resume data stay under --out; launch with nohup/tmux for detached runs.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/_python.sh"
exec "$PYTHON" "$HERE/../src/python/core/chapter_loop.py" "$@"
