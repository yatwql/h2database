#!/usr/bin/env python3
"""The snapshot screens' rows: three ways to freeze one, the list, and the trash.

Rows only. The palette, the confirmation prompts and the report viewer stay in
`app/tui.py`: this module decides what can be pressed, never how it looks, and the words
for a half and for a batch are the service's (`core/snapshots.py`) rather than a third
vocabulary of its own.
"""

from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import menu, snapshots
from lib import _fsutil


def snapshot_label(record: dict) -> str:
    """One snapshot as a row: what it holds, whether it is paired, and how big."""
    holdings = snapshots.HOLDS_TEXT[record["holds"]]
    paired = "成对 " + "、".join(record["companions"]) if record["companions"] else "单边"
    return (
        f"{holdings} · {paired} · {snapshots.BATCH_TEXT[record['batch_agrees']]} · "
        f"{record['files']} 个文件 · {record['bytes']} 字节"
    )


def snapshot_rows() -> list[tuple[str, str, str]]:
    """The snapshot screen: three ways to freeze one, then the ones this book has.

    A row is one request, so every snapshot carries its compare row (Enter) and `x` moves
    the row under the cursor into the trash; numbering the rows is what makes the list
    addressable by key at all, which a bare selection does not. The three creation rows
    also answer to M / D / B (`menu.LETTER_ALIASES`): the list renumbers itself as
    snapshots come and go, the kind of snapshot wanted does not.
    """
    # 成对排第一：它是最常用的那一种（手稿与产物互相记关联、共享同批），只手稿排第三。
    rows = [
        ("1", menu.SNAPSHOT_CREATE_PREFIX + "pair", "建立快照：手稿 + 产物成对（同批）"),
        ("2", menu.SNAPSHOT_CREATE_PREFIX + "artifacts", "建立快照：只冻结产物（dist）"),
        ("3", menu.SNAPSHOT_CREATE_PREFIX + "manuscript", "建立快照：只冻结手稿"),
    ]
    try:
        records = snapshots.list_snapshots()
    except snapshots.SnapshotError as exc:
        return rows + [(menu.BACK_KEY, menu.BACK_ACTION, f"（读不出快照：{exc}）")]
    for index, record in enumerate(records, start=4):
        rows.append(
            (
                str(index),
                menu.SNAPSHOT_COMPARE_PREFIX + record["label"],
                f"比对 {record['label']}（{snapshot_label(record)}）",
            )
        )
    if not records:
        rows.append(("4", menu.SNAPSHOT_COMPARE_PREFIX, "（这本书还没有快照）"))
    rows.append(
        (
            menu.SNAPSHOT_TRASH_ROW,
            menu.OPEN_PREFIX + menu.SNAPSHOT_TRASH_SCREEN,
            "回收站：恢复 / 清空",
        )
    )
    return rows + [(menu.BACK_KEY, menu.BACK_ACTION, "返回上一级")]


def trash_rows() -> list[tuple[str, str, str]]:
    """The trash screen: what can be put back, and the one way to lose it for good."""
    try:
        entries = snapshots.list_trash()
    except snapshots.SnapshotError as exc:
        entries, broken = [], str(exc)
    else:
        broken = ""
    rows = [
        (
            str(index),
            menu.SNAPSHOT_RESTORE_PREFIX + record["entry"],
            f"恢复 {record['entry']}（原标签 {record['label']}，"
            f"删除于 {record['deleted_at'] or '—'}）",
        )
        for index, record in enumerate(entries, start=1)
    ]
    if broken:
        rows.append(("1", menu.SNAPSHOT_RESTORE_PREFIX, f"（读不出回收站：{broken}）"))
    elif not entries:
        rows.append(("1", menu.SNAPSHOT_RESTORE_PREFIX, "（回收站是空的）"))
    rows.append(("x", menu.SNAPSHOT_EMPTY_TRASH_ACTION, "清空回收站（彻底删除，不可撤销）"))
    return rows + [(menu.BACK_KEY, menu.BACK_ACTION, "返回上一级")]

def _finish(code: int, text: str, paint) -> str:
    """One line, coloured by the channel: the rows module never picks a colour itself."""
    return paint(code, text.strip())


def delete(rows: list, cursor: int, confirm, paint, run) -> str:
    """Move the snapshot under the cursor into the trash, after the one question."""
    chosen = rows[cursor][1] if rows else ""
    prefix = menu.SNAPSHOT_COMPARE_PREFIX
    label = chosen[len(prefix) :] if chosen.startswith(prefix) else ""
    if not label:
        return paint(2, "这一行不是快照：先把光标移到要删的那一份")
    if not confirm(f"把快照 {label} 移进回收站？（不删除，可以恢复）"):
        return paint(0, f"已取消，{label} 未移动")
    code, text = run("snapshot-delete", label=label)
    return _finish(code, text, paint)

def report_text(path: str) -> str:
    """The saved report as text, or "" when it cannot be read."""
    if not path or not os.path.isfile(path):
        return ""
    try:
        return _fsutil.read_text_raw(path).strip()
    except OSError:
        return ""


def compare(label: str, detail_of, paint, view, say) -> str:
    """Measure one snapshot, then show the saved report.

    The measurement prints nothing while it runs, so `say` gets a line first: a keypress
    that answers only after ten seconds reads as a keypress that did not land. The viewer
    opens on the report file, not on the console summary — the report is what carries the
    sections a reader compares (页数、密度、字体、版式结构).
    """
    if not label:
        return paint(2, "这一行不是快照：先把光标移到要比对的那一份")
    say(f"⠿ 正在比对 {label}…（只比它承载的那一侧；手稿与产物都要量一遍，通常十几秒）")
    started = time.perf_counter()
    detail = detail_of(label)
    elapsed = time.perf_counter() - started
    text = str(detail.get("text") or "").strip()
    if not detail.get("report"):
        return paint(2, text or "比对没有产生报告")
    sides = "+".join(detail.get("sides") or ()) or "两侧"
    body = report_text(str(detail["report"])) or text
    view(body, f"比对 {detail.get('label') or label}（{sides}）")
    return paint(0, f"报告已保存：{detail['report']}（用时 {elapsed:.0f} 秒）")
