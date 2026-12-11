#!/usr/bin/env python3
"""Re-lay every row of a box onto the columns its top edge claims, moving whitespace only.

A row whose wall stands on the column beside its box's edge draws a broken border, and
no corner count sees it: the corners pair, the fence still fits. `boxgraph.wall_rows`
reads the rows out (top edge defines two columns, display width counts CJK as two, a row
belongs to a box only when a wall stands within one column of both its edges), but a
reading does not put the wall back — the book's count stayed at zero because a person
re-spaced the rows by hand, one script per chapter. This is that pass as a command.

What it moves: whitespace. A wall one column out is brought back by moving a space
across it — the cell gives the space up, the gap on the other side takes it — so no
glyph is inserted, deleted or re-ordered and the row keeps its width. A row whose cell
is the box's own width has no space to give; that is the skip class below.

What it refuses, and reports as its own class rather than as a silent skip:

- `格内文字比顶边宽`: not one character can be given up, so no whitespace edit reaches
  the box's own columns. The fix is a wider frame, which belongs to the width batch
  (`docs/plan/ascii-boxes/`), not to this command — nothing here widens a box.
- `墙边借不到空白`: the column is out but the space to move is not there (content sits
  against the wall).

`--check` fails only on the rows this command *can* put back and has not: red means run
`--write`. A fence in one of the two refused classes is not something `--write` would
touch, so it does not turn the gate red — it is listed, counted, and left for a human.

Usage::

    python manuscript/align_boxes.py --check          # report; fail if a row is fixable
    python manuscript/align_boxes.py --write          # re-lay and write back
    python manuscript/align_boxes.py --chapter ch7-sql-execution.md --check
    python manuscript/align_boxes.py --check --json

Exit codes:
  0  no row needs re-laying (a refused row is listed, not failed)
  1  a row the command can re-lay is still off its column (`--check`)
  2  usage, or a chapter that is not in the manuscript
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict, dataclass, replace
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _errors, _fsutil, _mdutil, boxgraph

# The two rows this command does not put back, each with the reason a reader needs to
# act: one goes to the width batch, the other to whoever draws the row.
WIDE_CELL = "格内文字比顶边宽"
NO_ROOM = "墙边借不到空白"


@dataclass(frozen=True)
class Reading:
    """One row off its box's column: where it is, what owns it, and whether it is moveable."""

    file: str
    fence: int  # file line of the fence that opens the drawing (1-based)
    row: int  # line within the fence body (1-based, the same number `readability` prints)
    left: int  # display column of the box's left edge
    right: int  # display column of the box's right edge
    fixable: bool
    reason: str = ""


def walls(line: str) -> list[tuple[int, int]]:
    """(character index, display column) for every vertical stroke drawn on one row."""
    found: list[tuple[int, int]] = []
    column = 0
    for index, char in enumerate(line):
        if char in boxgraph.WALLS:
            found.append((index, column))
        column += _mdutil.display_width(char)
    return found


def nearest(found: list[tuple[int, int]], edge: int) -> tuple[int, int] | None:
    """This box's wall on the row: the stroke closest to the edge, within one column.

    The same window `boxgraph.nearest_wall` uses. Which box owns a row is decided there,
    and re-deciding it here with a different width would let the command re-lay a row the
    reading never blamed.
    """
    near = [wall for wall in found if abs(wall[1] - edge) <= 1]
    return min(near, key=lambda wall: abs(wall[1] - edge)) if near else None


def glyphs(text: str) -> str:
    """What a row says, with the whitespace taken out: the part no edit may change."""
    return "".join(char for char in text if not char.isspace())


def _trailing(text: str) -> int:
    return len(text) - len(text.rstrip(" "))


def _leading(text: str) -> int:
    return len(text) - len(text.lstrip(" "))


def shift_right_wall(line: str, index: int, delta: int) -> str | None:
    """Move the wall at `index` by `delta` columns, or None when no space can be moved.

    A space is taken from the cell and given to the gap after the wall (and the other
    way round for a right-hand move), so the row keeps its width and every glyph stays
    where it was drawn. With nothing but whitespace after the wall there is no gap to
    pay into: the cell gives the space up and the row gets shorter, which is exactly
    what a row drawn one column too wide needs.
    """
    if delta == 0:
        return line
    step = abs(delta)
    cell, gap = line[:index], line[index + 1 :]
    if gap.strip():
        if delta < 0:
            if _trailing(cell) < step:
                return None
            return cell[: len(cell) - step] + line[index] + " " * step + gap
        if _leading(gap) < step:
            return None
        return cell + " " * step + line[index] + gap[step:]
    if delta < 0:
        if _trailing(cell) < step:
            return None
        return cell[: len(cell) - step] + line[index] + gap
    return cell + " " * step + line[index] + gap


def shift_left_wall(line: str, index: int, delta: int) -> str | None:
    """Move the wall at `index` by `delta` columns, holding the cell where it is.

    The wall moves through the whitespace on the side it is moving towards, and the
    space it passed goes to the other side: the cell's text does not slide, so what the
    row says reads in the column it was drawn in.
    """
    if delta == 0:
        return line
    step = abs(delta)
    before, after = line[:index], line[index + 1 :]
    if delta < 0:
        if _trailing(before) < step:
            return None
        return before[: len(before) - step] + line[index] + " " * step + after
    if _leading(after) < step:
        return None
    return before + " " * step + line[index] + after[step:]


def cell_width(line: str, left: int, right: int) -> int:
    """Display width of what a row says inside its box, in columns (a CJK glyph takes two)."""
    return _mdutil.display_width(line[left + 1 : right].strip())


def relayout_row(line: str, body: list[str], box: boxgraph.Box) -> tuple[str, str]:
    """The row re-laid onto its box's columns, or `(line, reason)` when it cannot be.

    `body` is the drawing the box was read from: the columns come from its top edge, and
    quoting them from the box rather than re-measuring the row is what makes the target
    the box's own, not the row's.
    """
    edge_left, edge_right = boxgraph.edge_columns(body, box)
    found = walls(line)
    near_left, near_right = nearest(found, edge_left), nearest(found, edge_right)
    if near_left is None or near_right is None or near_left[0] >= near_right[0]:
        return line, NO_ROOM
    if cell_width(line, near_left[0], near_right[0]) > edge_right - edge_left - 1:
        return line, WIDE_CELL
    # the right wall first: its edits sit at or after its own index, so the left wall's
    # index still holds when the second edit runs
    moved = shift_right_wall(line, near_right[0], edge_right - near_right[1])
    if moved is None:
        return line, NO_ROOM
    moved = shift_left_wall(moved, near_left[0], edge_left - near_left[1])
    if moved is None or glyphs(moved) != glyphs(line):
        return line, NO_ROOM
    return moved, ""


def fences(lines: list[str]) -> list[tuple[int, int]]:
    """(first body line, one past the last) for each fenced block.

    The pairing is this module's only fence code, and it reads the shared rule
    (`_mdutil.fence_mask`) instead of deciding again what a fence is: a second reading of
    "is this line code" is how a gate and a rewriter come to disagree about a drawing.
    """
    mask = _mdutil.fence_mask(lines)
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


def _reading(
    file: str, fence: int, box: boxgraph.Box, row: int, body: list[str], fixed: bool
) -> Reading:
    left, right = boxgraph.edge_columns(body, box)
    return Reading(file=file, fence=fence, row=row + 1, left=left, right=right, fixable=fixed)


def align_fence(body: list[str], file: str, fence: int) -> tuple[list[str], list[Reading]]:
    """A re-laid copy of one fence body, with every row that was off its column.

    The rows are re-read after each pass (`boxgraph.wall_rows`), because moving one row
    can put a nested box's frame next to its own edge: the fence, not this loop, is the
    judge of whether the drawing is now aligned, and a fence that will not come out
    aligned is reported row by row instead of written half-fixed.

    A row whose cell is the box's own width stops the whole fence: the columns it needs
    are wider than the frame, so the rest of the fence cannot be judged until the frame
    is widened, and re-laying around it would produce a drawing nobody asked for.
    """
    original = list(body)
    off = boxgraph.wall_rows(original)
    if not off:
        return original, []
    if any(relayout_row(original[row], original, box)[1] == WIDE_CELL for box, row in off):
        return original, [
            replace(
                _reading(file, fence, box, row, original, False),
                reason=WIDE_CELL,
            )
            for box, row in off
        ]
    working = list(original)
    refused: dict[tuple[int, int, int], str] = {}
    for _pass in range(len(off) + 1):
        pairs = boxgraph.wall_rows(working)
        moved = False
        for box, row in pairs:
            key = (box.top, box.left, row)
            if key in refused:
                continue
            text, reason = relayout_row(working[row], working, box)
            if reason:
                refused[key] = reason
                continue
            if text != working[row]:
                working[row] = text
                moved = True
        if not moved:
            break
    readings: list[Reading] = []
    for box, row in off:
        reason = (
            "" if working[row] != original[row] else refused.get((box.top, box.left, row), NO_ROOM)
        )
        readings.append(
            replace(_reading(file, fence, box, row, original, not reason), reason=reason)
        )
    return working, readings


def scan(lines: list[str], file: str) -> tuple[list[str], list[Reading]]:
    """A re-laid copy of one manuscript file, and every row that was off a column."""
    working = list(lines)
    readings: list[Reading] = []
    for start, end in fences(lines):
        body = lines[start:end]
        laid, found = align_fence(body, file, start)
        if laid != body:
            working[start:end] = laid
        readings.extend(found)
    return working, readings


def counts(readings: list[Reading]) -> dict[str, int]:
    """Rows off their column per manuscript file: the reading the ratchet records."""
    found: dict[str, int] = {}
    for item in readings:
        found[item.file] = found.get(item.file, 0) + 1
    return found


def chapter_path(name: str) -> Path:
    """The manuscript file a `--chapter` argument names, or a refusal that says so."""
    path = Path(name)
    if not path.is_absolute():
        path = Path(_config.MANUSCRIPT_DIR) / name
    if not path.is_file():
        raise _errors.ToolError(f"没有这一章：{name}", 2)
    return path


def selected(chapter: str | None) -> list[Path]:
    """The files this run reads: one chapter, or the whole body in reading order."""
    if chapter:
        return [chapter_path(chapter)]
    return [Path(path) for path in _config.chapter_files(include_cover=False)]


def _report(readings: list[Reading], written: list[str], as_json: bool, fails: bool) -> int:
    """Print the reading and return the exit code the caller decided on.

    `fails` is passed in rather than derived here: whether a row is a failure depends on
    what the run was asked to do (a row that `--write` has just put back is not), and a
    report should not have to guess that from its own arguments.
    """
    fixable = [item for item in readings if item.fixable]
    left = [item for item in readings if not item.fixable]
    if as_json:
        payload = {
            "files": counts(readings),
            "rows": [asdict(item) for item in readings],
            "totals": {
                "rows": len(readings),
                "fixable": len(fixable),
                "left": len(left),
            },
            "written": written,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1 if fails else 0
    print(f"框墙列对齐：{len(readings)} 行错列（可修 {len(fixable)} 行，留给人 {len(left)} 行）")
    for item in readings:
        side = "可修" if item.fixable else item.reason
        print(
            f"  {item.file}:{item.fence} 行 {item.row}："
            f"框的边在第 {item.left}–{item.right} 列（{side}）"
        )
    if written:
        print(f"已写回 {len(written)} 个文件：{'、'.join(written)}")
    elif fails:
        print("跑 `--write` 把可修的行放回它自己的列上")
    return 1 if fails else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--check", action="store_true", help="只报；有可修的行即失败")
    parser.add_argument("--write", action="store_true", help="把重排写回手稿")
    parser.add_argument("--chapter", metavar="FILE", help="只处理这一章")
    parser.add_argument("--json", action="store_true", help="机器可读的输出")
    args = parser.parse_args(sys.argv[1:] if argv is None else list(argv))

    readings: list[Reading] = []
    written: list[str] = []
    for path in selected(args.chapter):
        file = _config.manuscript_rel(str(path))
        lines = _fsutil.read_text(str(path)).split("\n")
        laid, found = scan(lines, file)
        readings.extend(found)
        if args.write and laid != lines:
            _fsutil.write_text(str(path), "\n".join(laid))
            written.append(file)
    fails = any(item.fixable for item in readings) and not args.write
    return _report(readings, written, args.json, fails)


if __name__ == "__main__":
    sys.exit(_errors.run(main, sys.argv[1:]))
