#!/usr/bin/env bash
# Judge a manuscript edit before it is committed.
#
#   scripts/check-content-edit.sh            # the working tree against HEAD
#   scripts/check-content-edit.sh <revision> # against another revision
#
# Two questions in the order that catches damage cheapest first:
#   compare_prose          did the edit drop an identifier, number, coordinate, figure
#                          reference, hedge or strength word, or take sentences out of a
#                          paragraph?
#   make.py check --only   comprehension（术语首现是否还带着定义）、content_contract
#                          （图号/图注/图源/引用）、claims（有没有新增无据断言）
# A readability reading without these is not a result: a split once improved the ratio and
# cost the reader eleven term definitions.
set -uo pipefail
BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! . "$BOOK_DIR/scripts/_python.sh"; then
  exit 2
fi
REV="${1:-HEAD}"
FAILED=0
if "$PYTHON" "$BOOK_DIR/src/python/manuscript/compare_prose.py" --since "$REV"; then
  printf '  ok   compare_prose（改动没丢事实）\n'
else
  printf '  FAIL compare_prose（改动丢了事实）\n'
  FAILED=1
fi
if "$PYTHON" "$BOOK_DIR/src/python/make.py" check --only comprehension,content_contract,claims >/dev/null; then
  printf '  ok   读者侧、图注与引用、论断\n'
else
  printf '  FAIL 读者侧、图注与引用、论断\n'
  FAILED=1
fi
exit "$FAILED"
