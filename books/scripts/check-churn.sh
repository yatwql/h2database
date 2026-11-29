#!/usr/bin/env bash
# Format churn: files whose diff disappears under `git diff -w`.
#
# A formatter run rewrites the whole file (quotes, line breaks) and pushes it over the
# size budget; none of it is a decision anyone made. CLAUDE.md used to ask the reader to
# notice and revert it, which is what this wrapper now does.
PY=.venv/bin/python; [ -x "$PY" ] || PY=python3
exec "$(dirname "${BASH_SOURCE[0]}")/../$PY" "$(dirname "${BASH_SOURCE[0]}")/../src/python/check_runner.py" --churn "$@"
