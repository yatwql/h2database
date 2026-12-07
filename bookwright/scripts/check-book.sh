#!/usr/bin/env bash
# One book's content gates: what this manuscript says, judged on its own.
#
#   scripts/check-book.sh              # build, then the content category
#   scripts/check-book.sh --no-build   # judge what is already merged
#
# Separate from the toolchain tiers on purpose. A book that reads badly must not block a
# toolchain release, and a toolchain refactor must not be reported as a content failure:
# `check-fast.sh`/`check-full.sh` judge the toolchain, this judges the book, and each
# book's CI job (`book-<id>-content.yml`) runs this same command.
set -euo pipefail
BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if ! . "$BOOK_DIR/scripts/_python.sh"; then
  exit 2
fi
build=1
args=()
for arg in "$@"; do
  if [ "$arg" = "--no-build" ]; then
    build=0
  else
    args+=("$arg")
  fi
done
if [ "$build" = "1" ]; then
  # the structure gate compares the chapters against the merged document: judging a
  # merge built from someone else's edit reports content failures that are not there
  "$PYTHON" "$BOOK_DIR/src/python/make.py" build
fi
exec "$PYTHON" "$BOOK_DIR/src/python/make.py" check --category content --keep-going "${args[@]}"
