#!/usr/bin/env bash
# Release flow: status | gate | publish | manifest  (see src/python/release.py)
#
# The toolchain is a general method, not a book: this script names no book and no
# source tree. What it releases is the toolchain, and every artifact it names — the
# record, the title, the tag — is derived from TOOL_VERSION. The book's version and the
# analysed source's version are context inside the record, never its name.
#
#   scripts/release.sh status
#   scripts/release.sh publish --title "0.4 交付"
set -euo pipefail
BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-$BOOK_DIR/.venv/bin/python}"
[ -x "$PYTHON" ] || PYTHON="$(command -v python3)"
exec "$PYTHON" "$BOOK_DIR/src/python/release.py" "$@"
