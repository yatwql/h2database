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


class _LazyConfig:
    """Attribute access resolves the module `lib._config` in force *now*.

    A module-level `from lib import _config` binds the book active at import time; a
    process that switches books (the test fixture does) then reads the previous one.
    Call sites stay `_config.<name>`; only the binding moves behind this proxy.
    """

    def __getattr__(self, name: str):
        from lib import _config as config_module  # noqa: PLC0415 - resolved per access

        return getattr(config_module, name)


_config = _LazyConfig()

# the growth ledger in review-findings.md is a registration: every row names a file
# and its measured length, so both fall out of date together unless compared
LEDGER_REL = os.path.join('docs', 'managements', 'review-findings.md')
LEDGER_ROW_RE = re.compile(r'^(\|\s*`)([^`]+)(`\s+)(\d+)(\s*行\s*\|)', re.MULTILINE)
# The last measurement the ledger was written from. Keeping it here means the gate
# compares growth against reality instead of against a number a person had to
# transcribe by hand: a row that drifted by a line is not news, a file that grew
# past the threshold without the ledger following is.
STATE_NAME = 'file-length.json'
GROWTH_DEFAULT = 10


def measured(book_root: str | None = None) -> dict[str, int]:
    """Measured length of every file the ledger registers."""
    root = book_root or _config.BOOK_ROOT
    path = os.path.join(root, LEDGER_REL)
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
    files = payload.get('files') if isinstance(payload, dict) else None
    return {str(k): int(v) for k, v in (files or {}).items()
            if isinstance(v, (int, float))}




def write_state(book_root: str | None, lengths: dict[str, int]) -> str:
    """Record what the ledger now says; returns the path written."""
    path = state_path(book_root)
    _fsutil.ensure_dir(path)
    _fsutil.write_text(path, json.dumps({'files': dict(sorted(lengths.items()))},
                                        ensure_ascii=False, indent=2) + '\n')
    return path




def state_path(book_root: str | None = None) -> str:
    """Where the last measurement was recorded, so growth is measured from reality."""
    if book_root:
        return os.path.join(book_root, 'data', 'state', STATE_NAME)
    return _config.state_path(STATE_NAME)




def growth_limit() -> int:
    """Lines a registered file may grow before the ledger has to be updated."""
    raw = (_config.STYLE_POLICY.get('thresholds') or {}).get('ledger_growth', GROWTH_DEFAULT)
    try:
        return max(1, int(raw))
    except (TypeError, ValueError):
        return GROWTH_DEFAULT



