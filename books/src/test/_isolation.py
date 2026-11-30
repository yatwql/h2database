#!/usr/bin/env python3
"""What the suite may not change: a snapshot of the production directories.

The guard in `lib/_fsutil` refuses writes into `logs/` and `dist/`, but a guard only
stops the writes it can see — a direct `open(..., 'w')`, a child process with its own
environment, or a helper that never asks `_fsutil`. What a reader of the repository
needs to know is the *result*: after this run, are the production log and the
production artifacts the same bytes as before?

`snapshot()` records `(size, mtime)` per file — enough to say "it was written" without
hashing megabytes of PDF on every run — and `changes()` names what moved.
"""

from __future__ import annotations

import os

# The directories a test run must leave alone; both are git-ignored outputs of real
# runs, so any entry that changes here came from the suite.
# Directories a test run may write: only the production run log and the artifacts. A
# gate run has its own files under `logs/` (its report and `logs/gate/`), and those
# legitimately change while the suite runs under it.
GUARDED = ("dist",)
GUARDED_FILES = (os.path.join("logs", "bookwright.log"),
                 os.path.join("logs", "perf-history.jsonl"))


def snapshot(book_root: str, parts: tuple[str, ...] = GUARDED) -> dict[str, tuple[int, int]]:
    """`path -> (size, mtime)` for every file under the guarded directories."""
    out: dict[str, tuple[int, int]] = {}
    for name in GUARDED_FILES:
        path = os.path.join(book_root, name)
        try:
            stat = os.stat(path)
        except OSError:
            continue
        out[name] = (stat.st_size, int(stat.st_mtime))
    for part in parts:
        root = os.path.join(book_root, part)
        for folder, _dirs, files in os.walk(root):
            for name in files:
                path = os.path.join(folder, name)
                try:
                    stat = os.stat(path)
                except OSError:
                    continue
                out[os.path.relpath(path, book_root)] = (stat.st_size, int(stat.st_mtime))
    return out


def changes(
    before: dict[str, tuple[int, int]], after: dict[str, tuple[int, int]]
) -> dict[str, str]:
    """`path -> 'added' | 'gone' | 'rewritten'` for everything the run touched."""
    out: dict[str, str] = {}
    for path in sorted(set(before) | set(after)):
        if path not in after:
            out[path] = "gone"
        elif path not in before:
            out[path] = "added"
        elif before[path] != after[path]:
            out[path] = "rewritten"
    return out


def report(diff: dict[str, str]) -> str:
    """One line per change, for the run's summary."""
    return "\n".join(f"  {kind:<9} {path}" for path, kind in sorted(diff.items()))
