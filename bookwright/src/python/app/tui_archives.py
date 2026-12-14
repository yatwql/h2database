#!/usr/bin/env python3
"""The archive screen's rows: one per dated copy, and the trash line.

Rows only. The palette, the confirmation prompt and the report viewer stay in `app/tui.py`;
what a dated copy holds and where it goes when deleted is `core/archives.py`'s.

A date is the key: the list is built from data, so the numbering is positional and the
letters would move as copies age out. `x` acts on the row under the cursor — the same
key, and the same rule, as the snapshot screen's delete.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import archives, menu


def _megabytes(count: int) -> str:
    """Bytes as MB with one decimal: the unit an archive size is read in."""
    return f"{count / (1024 * 1024):.1f} MB"


def archive_rows() -> list[tuple[str, str, str]]:
    """One row per dated archive, newest first, plus the trash count and Back."""
    try:
        records = archives.list_archives()
    except OSError as exc:  # an unreadable archive tree is a row, not a crash
        return [(menu.BACK_KEY, menu.BACK_ACTION, f"（读不出归档：{exc}）")]
    rows = [
        (
            str(index),
            menu.ARCHIVE_DELETE_PREFIX + record["date"],
            f"{record['date']}  {archives.holds_text(record['kinds'])} · "
            f"{record['files']} 个文件 · {_megabytes(record['bytes'])} · "
            f"保留 {record['retention_days']} 天",
        )
        for index, record in enumerate(records, start=1)
    ]
    if not records:
        rows.append(("1", menu.BACK_ACTION, "（这本书还没有归档副本）"))
    gone = archives.trash()
    if gone:
        rows.append(
            (
                "t",
                menu.BACK_ACTION,
                f"回收站里有 {len(gone)} 份（{archives._shown(os.path.dirname(gone[0]['path']))}）：手动 mv 回去即可恢复",
            )
        )
    return rows + [(menu.BACK_KEY, menu.BACK_ACTION, "返回上一级")]


def delete_row(rows: list, cursor: int) -> str:
    """The archive date under the cursor, or "" when the row is not one."""
    chosen = rows[cursor][1] if rows else ""
    prefix = menu.ARCHIVE_DELETE_PREFIX
    return chosen[len(prefix) :] if chosen.startswith(prefix) else ""
