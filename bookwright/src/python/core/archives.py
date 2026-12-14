#!/usr/bin/env python3
"""A book's archive copies: list them, and delete one.

`data/archive/<book>/<YYYY-MM-DD>/` holds a copy of the manuscript and/or `dist/` as it
stood that day (`manuscript/archive.py` writes them, and ages them out by retention).
Until now nothing could answer "what is in there and how big is it": the directory was
gitignored, written by `make.py build`, and pruned by a policy the operator could not see.

Two verbs, no more. A dated copy is a safety net, not a history to curate, so the screen
shows the dates, what each one holds and how much room it takes, and offers one action —
move a date into `.trash/` (the same rule the snapshots follow: a wrong key costs an `mv`,
not a rebuild). Restoring is `mv` back by hand; that is deliberately not a menu row.

  list     every dated directory, newest first: contents, files, bytes, retention
  delete   move one date into `<archive>/<book>/.trash/<date>-<HHMMSS>/`

CLI, TUI and the Web console all call these; none of them decides a path or a name.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _archive
from lib._lazy import config as _config


class ArchiveError(Exception):
    """A refusal an operator can act on: unnamed date, unknown date, unreadable tree."""


def holds_text(kinds: list[str]) -> str:
    """What one dated copy contains, in the words the listing uses."""
    named = {"manuscript": "手稿", "dist": "产物"}
    if not kinds:
        return "（空）"
    return " + ".join(named.get(kind, kind) for kind in kinds)


def list_archives() -> list[dict]:
    """Every dated archive of the current book, newest first.

    Each record carries what the listing needs and nothing derived: the date, the
    contents, how many files and bytes, and the retention window in force — so the
    question "will this go away next build" is answered without reading the policy.
    """
    return _archive.entries()


def trash(book_dir: str | None = None) -> list[dict]:
    """Deleted archives of this book, newest first."""
    return _archive.trash_entries(book_dir)


def delete(date: str = "") -> dict:
    """Move one dated copy into the archive trash and report where it went.

    No `force` and no suffix: a date happens once. A date that is not there is an
    error rather than a silent no-op — a typo must not read as "deleted".
    """
    date = (date or "").strip()
    if not date:
        raise ArchiveError("没有指明要删哪一份归档（用日期，如 2026-12-07）")
    target = _archive.trash_root()
    try:
        moved = _archive.to_trash(date)
    except FileNotFoundError as exc:
        raise ArchiveError(f"这本书没有 {date} 这一份归档") from exc
    except (OSError, ValueError) as exc:
        raise ArchiveError(str(exc)) from exc
    return {
        "date": date,
        "moved_to": moved,
        "trash": _shown(target),
        "remaining": len(_archive.entries()),
    }


def restore(entry: str = "") -> dict:
    """Put one trashed archive back; the date it carried is the name it returns to."""
    entry = (entry or "").strip()
    if not entry:
        raise ArchiveError("没有指明要恢复哪一份（用回收站里的目录名）")
    try:
        path = _archive.restore(entry)
    except FileNotFoundError as exc:
        raise ArchiveError(f"回收站里没有 {entry}") from exc
    except (OSError, ValueError) as exc:
        raise ArchiveError(str(exc)) from exc
    return {"entry": entry, "restored_to": path, "date": os.path.basename(path)}


def empty_trash() -> list[str]:
    """Remove every trashed archive for good — the one step that cannot be undone."""
    try:
        return _archive.empty_trash()
    except (OSError, ValueError) as exc:
        raise ArchiveError(str(exc)) from exc


def _shown(path: str) -> str:
    """A path the way the rest of the tool prints them: relative to the tree."""
    return os.path.relpath(path, _config.TOOLCHAIN_ROOT)
