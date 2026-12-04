#!/usr/bin/env bash
# Create bookwright/.venv and install the toolchain dependencies.
#
#   bookwright/scripts/bootstrap.sh                     # runtime extras only
#   bookwright/scripts/bootstrap.sh --dev               # + lint/coverage/typecheck
#   bookwright/scripts/bootstrap.sh --check             # report state, install nothing
#   bookwright/scripts/bootstrap.sh --with-epubcheck    # + the EPUB reading-side checker
#   bookwright/scripts/bootstrap.sh --with-epubcheck --dry-run   # say what it would do
#
# `--with-epubcheck` (or `BOOK_EPUBCHECK=1`) fetches the epubcheck jar into
# `data/tmp/epubcheck/` and prints the `EPUBCHECK_JAR` export the delivery needs. It is
# not the default and never fails the bootstrap: the reading-side gate reports a missing
# tool and skips, so a host without a JVM still builds, it just cannot read the EPUB.
#
# Uses uv when available (fast), otherwise python3 -m venv + pip.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BOOK_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV="$BOOK_DIR/.venv"
DEV=0
CHECK_ONLY=0
WITH_EPUBCHECK=0
DRY_RUN=0
for arg in "$@"; do
  case "$arg" in
    --dev) DEV=1 ;;
    --check) CHECK_ONLY=1 ;;
    --with-epubcheck) WITH_EPUBCHECK=1 ;;
    --dry-run) DRY_RUN=1 ;;
    *) echo "usage: bootstrap.sh [--dev] [--check] [--with-epubcheck] [--dry-run]" >&2; exit 2 ;;
  esac
done
# the environment is the other way to ask: CI sets it once instead of per command
if [ "${BOOK_EPUBCHECK:-0}" = "1" ]; then WITH_EPUBCHECK=1; fi

EPUBCHECK_VERSION="${BOOK_EPUBCHECK_VERSION:-5.1.0}"
EPUBCHECK_URL="https://github.com/w3c/epubcheck/releases/download/v${EPUBCHECK_VERSION}/epubcheck-${EPUBCHECK_VERSION}.zip"
EPUBCHECK_DIR="$BOOK_DIR/data/tmp/epubcheck"
EPUBCHECK_JAR="$EPUBCHECK_DIR/epubcheck.jar"

# Everything this script would do, in order, without doing it. Kept as one function so
# the plan and the run cannot say different things.
plan() {
  echo "venv   : $VENV"
  echo "reqs   : $REQ"
  if [ "$WITH_EPUBCHECK" -eq 1 ]; then
    echo "epubcheck: download $EPUBCHECK_URL"
    echo "epubcheck: unpack epubcheck.jar → $EPUBCHECK_JAR"
    echo "epubcheck: export EPUBCHECK_JAR=$EPUBCHECK_JAR"
  else
    echo "epubcheck: not requested (pass --with-epubcheck or BOOK_EPUBCHECK=1)"
  fi
}

install_epubcheck() {
  if [ -f "$EPUBCHECK_JAR" ] && [ -f "$EPUBCHECK_DIR/.version" ] \
     && [ "$(cat "$EPUBCHECK_DIR/.version")" = "$EPUBCHECK_VERSION" ]; then
    echo "epubcheck: $EPUBCHECK_JAR ($EPUBCHECK_VERSION) already installed"
  else
    echo "epubcheck: fetching $EPUBCHECK_URL"
    mkdir -p "$EPUBCHECK_DIR"
    local archive="$EPUBCHECK_DIR/epubcheck.zip"
    if command -v curl >/dev/null 2>&1; then
      curl -fsSL -o "$archive" "$EPUBCHECK_URL" || true
    elif command -v wget >/dev/null 2>&1; then
      wget -q -O "$archive" "$EPUBCHECK_URL" || true
    else
      echo "epubcheck: neither curl nor wget found; download the jar yourself" >&2
      return 0
    fi
    if [ ! -s "$archive" ]; then
      echo "epubcheck: download failed; the delivery will skip the reading-side gate" >&2
      return 0
    fi
    if ! command -v unzip >/dev/null 2>&1; then
      echo "epubcheck: unzip not found; the archive is at $archive" >&2
      return 0
    fi
    unzip -o -q -d "$EPUBCHECK_DIR" "$archive" "epubcheck-${EPUBCHECK_VERSION}/epubcheck.jar" \
      || { echo "epubcheck: unpack failed; the archive is at $archive" >&2; return 0; }
    mv -f "$EPUBCHECK_DIR/epubcheck-${EPUBCHECK_VERSION}/epubcheck.jar" "$EPUBCHECK_JAR"
    rm -f "$archive"
    rm -rf "$EPUBCHECK_DIR/epubcheck-${EPUBCHECK_VERSION}"
    echo "$EPUBCHECK_VERSION" > "$EPUBCHECK_DIR/.version"
  fi
  echo "epubcheck: next steps — export EPUBCHECK_JAR=$EPUBCHECK_JAR"
  echo "epubcheck:             then \`make.py deliver\` writes dist/epubcheck.json"
}

PYTHON="${PYTHON:-python3}"
REQ="$BOOK_DIR/requirements.txt"
if [ "$DEV" -eq 1 ]; then REQ="$BOOK_DIR/requirements-dev.txt"; fi

if [ "$DRY_RUN" -eq 1 ]; then
  plan
  exit 0
fi

if [ "$CHECK_ONLY" -eq 1 ]; then
  if [ -x "$VENV/bin/python" ]; then
    echo "venv   : $VENV ($("$VENV/bin/python" -V 2>&1))"
  else
    echo "venv   : missing (run bootstrap.sh)"
  fi
  echo "reqs   : $REQ"
  if [ -f "$EPUBCHECK_JAR" ]; then
    echo "epubcheck: $EPUBCHECK_JAR (export EPUBCHECK_JAR=$EPUBCHECK_JAR)"
  else
    echo "epubcheck: not installed (reading-side gate will skip)"
  fi
  exit 0
fi

if command -v uv >/dev/null 2>&1; then
  uv venv --allow-existing "$VENV" >/dev/null
  uv pip install --python "$VENV/bin/python" -q -r "$REQ"
else
  [ -x "$VENV/bin/python" ] || "$PYTHON" -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q --upgrade pip
  "$VENV/bin/python" -m pip install -q -r "$REQ"
fi
echo "bootstrap: $VENV ready ($REQ)"

if [ "$WITH_EPUBCHECK" -eq 1 ]; then
  install_epubcheck
fi
