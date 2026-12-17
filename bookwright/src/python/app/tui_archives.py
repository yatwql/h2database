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
    rows.append(
        (
            "t",
            menu.OPEN_PREFIX + menu.ARCHIVE_TRASH_SCREEN,
            f"回收站：恢复 / 清空（现在 {len(gone)} 份）",
        )
    )
    return rows + [(menu.BACK_KEY, menu.BACK_ACTION, "返回上一级")]


def trash_rows() -> list[tuple[str, str, str]]:
    """The archive trash: what can be put back, and the one way to lose it for good."""
    try:
        records = archives.trash()
    except OSError as exc:  # an unreadable trash is a row, not a crash
        return [(menu.BACK_KEY, menu.BACK_ACTION, f"（读不出回收站：{exc}）")]
    rows = [
        (
            str(index),
            menu.ARCHIVE_RESTORE_PREFIX + record["entry"],
            f"恢复 {record['date']}（目录 {record['entry']}，{record['files']} 个文件 · "
            f"{_megabytes(record['bytes'])}）",
        )
        for index, record in enumerate(records, start=1)
    ]
    if not records:
        rows.append(("1", menu.BACK_ACTION, "（归档回收站是空的）"))
    return rows + [(menu.BACK_KEY, menu.BACK_ACTION, "返回上一级")]


def restore_row(rows: list, cursor: int) -> str:
    """The trash entry under the cursor, or "" when the row is not one."""
    chosen = rows[cursor][1] if rows else ""
    prefix = menu.ARCHIVE_RESTORE_PREFIX
    return chosen[len(prefix) :] if chosen.startswith(prefix) else ""


def delete_row(rows: list, cursor: int) -> str:
    """The archive date under the cursor, or "" when the row is not one."""
    chosen = rows[cursor][1] if rows else ""
    prefix = menu.ARCHIVE_DELETE_PREFIX
    return chosen[len(prefix) :] if chosen.startswith(prefix) else ""


def _finish(code: int, text: str, paint) -> str:
    """One line, coloured by the channel: the rows module never picks a colour itself."""
    return paint(code, text.strip())


def delete(rows: list, cursor: int, confirm, paint, run) -> str:
    """Move the archive under the cursor into the trash, after the one question."""
    date = delete_row(rows, cursor)
    if not date:
        return paint(2, "这一行不是归档副本：先把光标移到要删的那一份")
    if not confirm(f"把 {date} 这一份归档移进回收站？（可以移回，不是删除）"):
        return paint(0, f"已取消，{date} 未改动")
    code, text = run("archive-delete", date=date)
    return _finish(code, text, paint)


def restore(rows: list, cursor: int, paint, run) -> str:
    """Put the trashed archive under the cursor back on its date."""
    entry = restore_row(rows, cursor)
    if not entry:
        return paint(2, "这一行不是回收站里的副本")
    code, text = run("archive-restore", date=entry)
    return _finish(code, text, paint)


def empty_trash(confirm, paint, run) -> str:
    """Empty the archive trash — the one step that cannot be undone."""
    if not confirm("彻底删除归档回收站里的所有副本？这一步不能撤销。"):
        return paint(0, "已取消，回收站未改动")
    code, text = run("archive-empty-trash")
    return _finish(code, text, paint)
