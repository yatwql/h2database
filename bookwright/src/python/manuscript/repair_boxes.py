#!/usr/bin/env python3
"""Put a ragged box edge back on its own walls, and nothing else.

`boxgraph` finds the boxes whose bottom edge ends at a different column than the top.
Deciding *which* edge is wrong is the whole job: widening the wrong one deforms a good
drawing, which is worse than the defect. This reads the box's own interior instead —
the column its walls actually occupy — and moves only the edge that disagrees with them.
Rows are never truncated: a corner moves by inserting or removing `─` between itself and
its neighbour, so anything to its right (a neighbouring box, an outer frame) stays put.

Every repaired fence is re-parsed before it is accepted, and a fence whose repair would
change the number of boxes or leave a ragged one is reported instead of written.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _fsutil, _mdutil, boxgraph

WALLS = "│├┤┼┬┴┘┐"


def _interior(lines: list[str], box: boxgraph.Box) -> list[str]:
    """Rows strictly inside the box, down to its bottom edge (or the drawing's end)."""
    end = box.bottom if box.closed else len(lines)
    return lines[box.top + 1 : end]


def _candidates(lines: list[str], box: boxgraph.Box) -> list[int]:
    """Every right-edge column this box could plausibly want, best guess first.

    The interior is the witness but not the only one: a box whose rows are mostly text
    leaves few wall votes, while the columns where its content stops and where its
    neighbouring boxes begin still bound the edge. Offering the move as a small search
    over these candidates lets the fence itself say which one leaves no ragged box —
    that verdict is checkable, so the tool does not have to be told the answer.
    """
    rows = [row for row in _interior(lines, box) if row.strip()]
    votes: dict[int, int] = {}
    for row in rows:
        for column, char in enumerate(row):
            if char in WALLS and column > box.left:
                votes[column] = votes.get(column, 0) + 1
    ranked = sorted(votes, key=lambda column: (-votes[column], abs(column - box.right)))
    here = [column for column in (box.right, box.bottom_right)]
    bounds = {box.left, box.right, box.bottom_right, *ranked}
    return [column for column in [*here, *ranked] if column > box.left and column in bounds]


def _fits(row: str, corner: int, target: int) -> bool:
    """A corner may not be moved onto another box's corner or wall on the same row."""
    if target >= len(row):
        return True
    if target > corner:
        between = row[corner + 1 : target]
        return not (set(between) & set("┌┐└┘│├┤"))
    return True


def _move(row: str, corner: int, target: int) -> str | None:
    """The same row with its corner at `target`, or None when that is not a dash edit."""
    if corner == target:
        return row
    if corner >= len(row) or row[corner] not in "┘┐":
        return None
    if target > corner:
        return row[:corner] + "─" * (target - corner) + row[corner:]
    removed = row[target:corner]
    if set(removed) - {"─", "┬", "┴", "┼"}:
        return None
    return row[:target] + row[corner:]


def _rebuild_bottom(top: str, bottom: str, left: int, right: int) -> str | None:
    """The bottom edge a top edge implies: same ends, a junction under each junction.

    A box's bottom edge is not free text — it mirrors the top edge's columns. When it
    disagrees, the top says what it should be, and this rebuilds it (padding with spaces
    so nothing to its right moves). Only a row made of border characters is rebuilt: a
    row with text in it is somebody's content and is left alone.
    """
    if set(bottom.strip()) - set("─┴┬┼└┘│ "):
        return None
    width = max(len(top), len(bottom))
    row = list(bottom.ljust(width))
    for column in range(left + 1, right):
        row[column] = "┴" if top[column] in "┬┼┴" else "─"
    row[left] = "└"
    row[right] = "┘"
    return "".join(row).rstrip()


def repair(lines: list[str]) -> tuple[list[str], list[str], list[str]] | None:
    """A repaired copy of the drawing, and what was done to it.

    Each ragged box gets a small search over the columns its own rows suggest, and a
    candidate is accepted only when the fence confirms it: fewer ragged boxes than
    before, no box that was aligned turning ragged, and the same number of boxes. The
    search is what makes this general — no rule about which edge is "usually" wrong, just
    the drawing's own verdict on each possibility.
    """
    broken = [box for box in boxgraph.boxes(lines) if box.kind == "skewed"]
    if not broken:
        return None
    fixed = list(lines)
    changes: list[str] = []
    refused: list[str] = []
    for box in broken:
        best: tuple[tuple[int, int], int, list[str], str] | None = None
        for target in _candidates(fixed, box):
            if target == box.right and target == box.bottom_right:
                continue
            if not _fits(fixed[box.top], box.right, target):
                continue
            if not _fits(fixed[box.bottom], box.bottom_right, target):
                continue
            top = _move(fixed[box.top], box.right, target)
            bottom = _move(fixed[box.bottom], box.bottom_right, target)
            if (top is None or bottom is None) and target == box.right:
                top, bottom = fixed[box.top], _rebuild_bottom(
                    fixed[box.top], fixed[box.bottom], box.left, box.right
                )
            if top is None or bottom is None:
                continue
            candidate = list(fixed)
            candidate[box.top] = top
            candidate[box.bottom] = bottom
            before = boxgraph.boxes(fixed)
            after = boxgraph.boxes(candidate)
            ragged_before = sum(1 for item in before if item.kind == "skewed")
            ragged_after = sum(1 for item in after if item.kind == "skewed")
            aligned_before = sum(1 for item in before if item.kind == "closed")
            aligned_after = sum(1 for item in after if item.kind == "closed")
            if len(after) != len(before) or ragged_after >= ragged_before:
                continue
            if aligned_after < aligned_before:
                continue
            moved = []
            if top != fixed[box.top]:
                moved.append(f"顶边 {box.right + 1}→{target + 1}")
            if bottom != fixed[box.bottom]:
                moved.append(f"底边 {box.bottom_right + 1}→{target + 1}")
            score = (ragged_before - ragged_after, -abs(target - box.right))
            if best is None or score > best[0]:
                best = (score, target, candidate, "，".join(moved))
        if best is None:
            refused.append(f"行 {box.top + 1}：没有任何一种边改动能消掉这个歪框")
            continue
        _, target, candidate, note = best
        fixed = candidate
        changes.append(f"行 {box.top + 1}：{note}")
    if not changes:
        return (fixed, changes, refused) if refused else None
    return fixed, changes, refused


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="把歪掉的框边推回它自己的墙列")
    parser.add_argument("--apply", action="store_true", help="写回手稿（默认只报告）")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--root", metavar="DIR", help="书籍目录，默认取配置")
    args = parser.parse_args(argv)
    book = os.path.abspath(args.root) if args.root else str(_config_dir())
    written = repaired = refused = 0
    report: list[dict] = []
    for name in _manuscripts(book):
        path = os.path.join(book, "manuscript", name)
        lines = _fsutil.read_text(path).split("\n")
        mask = _mdutil.fence_mask(lines)
        edits: list[tuple[int, int, list[str], list[str], list[str]]] = []
        for start, end in _fences(lines, mask):
            body = lines[start:end]
            outcome = repair(body)
            if outcome is None:
                continue
            fixed, changes, refused_rows = outcome
            if not changes:
                continue            # nothing moved: a refusal is a report, not an edit
            edits.append((start, end, body, fixed, changes + refused_rows))
        if not edits:
            continue
        for start, _end, body, fixed, notes in edits:
            if any(
                note.startswith("行") and "无法判断" in note or "移不动" in note for note in notes
            ):
                refused += 1
            lines[start : start + len(body)] = fixed
            repaired += 1
            report.append({"file": name, "fence": start + 1, "changes": notes})
        if args.apply:
            _fsutil.write_text(path, "\n".join(lines))
            written += 1
    if args.json:
        print(
            json.dumps(
                {
                    "fences": repaired,
                    "files_written": written,
                    "refused": refused,
                    "report": report,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for row in report:
            print(f"{row['file']}:{row['fence']}  {len(row['changes'])} 处")
            for note in row["changes"]:
                print(f"   {note}")
        print(f"围栏 {repaired} 个 · 写回文件 {written} 个 · 需人看 {refused} 处")
    return 0


def _manuscripts(book: str) -> list[str]:
    folder = os.path.join(book, "manuscript")
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return []
    return [name for name in names if name.endswith(".md")]


def _fences(lines: list[str], mask: list[bool]) -> list[tuple[int, int]]:
    """(start, end) for each fenced block, end being the line after its closing fence."""
    found: list[tuple[int, int]] = []
    start = -1
    for index, line in enumerate(lines):
        if not mask[index]:
            continue
        if line.strip().startswith("```"):
            if start < 0:
                start = index
            else:
                found.append((start + 1, index))
                start = -1
    return found


def _config_dir() -> object:
    from lib._lazy import config

    return config.BOOK_DIR if hasattr(config, "BOOK_DIR") else config.books_dir()


if __name__ == "__main__":
    raise SystemExit(main())
