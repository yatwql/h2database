#!/usr/bin/env bash
# Format churn: files whose diff disappears under `git diff -w`.
#
# A formatter run rewrites the whole file (quotes, line breaks) and pushes it over the
# size budget; none of it is a decision anyone made. CLAUDE.md used to ask the reader to
# notice and revert it, which is what this wrapper now does.
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! . "$root/scripts/_python.sh"; then
  exit 2
fi
py="$PYTHON"
exec "$py" "$root/src/python/check_runner.py" --churn "$@"
