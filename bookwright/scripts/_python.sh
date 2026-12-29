#!/usr/bin/env bash
# The one interpreter this checkout runs on, resolved the same way by every wrapper.
#
# `.venv` first, because that is the environment `bootstrap.sh` installed the pinned
# dependencies into. `$PYTHON` may name another one on purpose (CI installs into the
# runner's interpreter), but a missing `.venv` is not a reason to quietly run whatever
# `python3` happens to be on PATH: that interpreter has different dependencies, and a
# gate that fails there says nothing about this tree. Say it and stop.
#
# Usage: `if ! source "$(dirname "$0")/_python.sh"; then exit 2; fi`
# Sets PYTHON to the interpreter to exec.

BOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ -z "${PYTHON:-}" ]; then
  if [ -x "$BOOK_DIR/.venv/bin/python" ]; then
    PYTHON="$BOOK_DIR/.venv/bin/python"
  elif [ -n "${BOOK_ALLOW_SYSTEM_PYTHON:-}" ]; then
    PYTHON="$(command -v python3 || true)"
    echo "warning: .venv 缺失，按 BOOK_ALLOW_SYSTEM_PYTHON 用 $PYTHON" >&2
  else
    SYS_PYTHON="$(command -v python3 || true)"
    BOOT="$BOOK_DIR/scripts/bootstrap.sh"
    if [ -z "${BOOK_NO_AUTO_BOOTSTRAP:-}" ] && [ -n "$SYS_PYTHON" ] && [ -f "$BOOT" ]; then
      echo "info: .venv 缺失，首次自动运行 scripts/bootstrap.sh ..." >&2
      bash "$BOOT" >&2 || true
      if [ -x "$BOOK_DIR/.venv/bin/python" ]; then
        PYTHON="$BOOK_DIR/.venv/bin/python"
      fi
    fi
    if [ -z "${PYTHON:-}" ]; then
      if [ -n "$SYS_PYTHON" ]; then
        PYTHON="$SYS_PYTHON"
        echo "info: 使用系统 python3 $PYTHON（.venv 不可用）" >&2
      else
        echo "error: 没有 $BOOK_DIR/.venv/bin/python（先跑 bookwright/scripts/bootstrap.sh）" >&2
        echo "       确实要用别的解释器：显式给 PYTHON=/path/to/python，或设 BOOK_ALLOW_SYSTEM_PYTHON=1" >&2
        return 2
      fi
    fi
  fi
fi

if [ ! -x "$PYTHON" ] && ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "error: 找不到解释器 $PYTHON" >&2
  return 2
fi
return 0
