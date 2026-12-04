#!/usr/bin/env python3
"""File-length measurement and the growth ledger's shape.

The gate (`audit/file_length.py`) judges; the ledger writer (`core/ledger.py`) edits a
management document. Both need the same measurement and the same row pattern, and
neither may import the other — so both live here, once.
"""

from __future__ import annotations

import json
import os
import re

from lib import _errors, _fsutil
from lib._lazy import config as _config

# the growth ledger in review-findings.md is a registration: every row names a file
# and its measured length, so both fall out of date together unless compared. The
# document tree is `[paths] docs`, so its book-relative name is derived from that
# reader — and derived per call, like every other config read in this module: the lazy
# binding exists so a process that switches books reads the book in force now.
LEDGER_NAME = "review-findings.md"
LEDGER_ROW_RE = re.compile(r"^(\|\s*`)([^`]+)(`\s+)(\d+)(\s*行\s*\|)", re.MULTILINE)


def ledger_rel() -> str:
    """The growth ledger's book-relative name: `managements/` under `[paths] docs`."""
    return os.path.join(
        os.path.relpath(_config.DOCS_DIR, _config.TOOLCHAIN_ROOT), "managements", LEDGER_NAME
    )


# The last measurement the ledger was written from. Keeping it here means the gate
# compares growth against reality instead of against a number a person had to
# transcribe by hand: a row that drifted by a line is not news, a file that grew
# past the threshold without the ledger following is.
STATE_NAME = "file-length.json"
GROWTH_DEFAULT = 10


def measured(book_root: str | None = None) -> dict[str, int]:
    """Measured length of every file the ledger registers."""
    root = book_root or _config.TOOLCHAIN_ROOT
    path = os.path.join(root, ledger_rel())
    out: dict[str, int] = {}
    if not os.path.isfile(path):
        return out
    for line in _fsutil.read_lines(path):
        match = LEDGER_ROW_RE.match(line)
        if match is None:
            continue
        target = os.path.join(root, match.group(2))
        if os.path.isfile(target):
            out[match.group(2)] = len(_fsutil.read_lines(target))
    return out


def read_state(path: str) -> dict[str, int]:
    """The lengths the ledger was last written from; empty when unreadable."""
    try:
        payload = json.loads(_fsutil.read_text(path))
    except (OSError, json.JSONDecodeError, _errors.ToolError):
        return {}
    files = payload.get("files") if isinstance(payload, dict) else None
    return {str(k): int(v) for k, v in (files or {}).items() if isinstance(v, (int, float))}


def write_state(book_root: str | None, lengths: dict[str, int]) -> str:
    """Record what the ledger now says; returns the path written."""
    path = state_path(book_root)
    _fsutil.ensure_dir(path)
    _fsutil.write_text(
        path,
        json.dumps({"files": dict(sorted(lengths.items()))}, ensure_ascii=False, indent=2) + "\n",
    )
    return path


def state_path(book_root: str | None = None) -> str:
    """Where the last measurement was recorded, so growth is measured from reality."""
    if book_root:
        return os.path.join(book_root, "data", "state", STATE_NAME)
    return _config.state_path(STATE_NAME)


def growth_limit() -> int:
    """Lines a registered file may grow before the ledger has to be updated."""
    raw = (_config.STYLE_POLICY.get("thresholds") or {}).get("ledger_growth", GROWTH_DEFAULT)
    try:
        return max(1, int(raw))
    except (TypeError, ValueError):
        return GROWTH_DEFAULT
