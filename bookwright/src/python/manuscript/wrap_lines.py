#!/usr/bin/env python3
"""Wrap a prose line at a clause mark, inserting a break and changing nothing else.

The manuscript is hard-wrapped and the length gate counts characters per line, so a
paragraph written as one 400-character line fails the gate while the same paragraph in
four lines passes. Hand-cutting at a comma gets it wrong often enough to hurt: the last
two attempts each cut a reference or an inline code span in half (`exercises`,
`style_rules`). This tool cuts only where the reading is unaffected:

- after `，` or `、` — never after `。！？；`, where the reading takes a sentence boundary;
- never inside an inline code span, a bold or italic run, or a link: the renderer parses
  inline markdown line by line, so a `**…**` split across a break renders as literal
  asterisks;
- never inside a table row, a fence, a heading, a quote, an image line or a figure caption
  (`_mdutil.long_line_prose` decides, the same predicate the length gate counts with);
- the continuation starts at column 0 (a leading space would make it a code block), and
  no character is added or removed.

`--check` reports what it would do and exits 1 when a line still needs a break; `--write`
writes the files. Every rewritten file is re-read and compared with its original after
the breaks are removed, so a run that changed a character is refused instead of written.
"""

from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _fsutil, _mdutil

# A break lands after one of these. Clause marks always; a sentence ending only when the
# line has no clause mark within the width (`--after-sentence`), because `claims` reads the
# sentence a coordinate is cited in and a break there hands it half a claim.
CUT_MARKS = "，、"
SENTENCE_MARKS = "。！？"
# Inline spans whose markers the renderer parses within one line. A break inside one
# leaves the markers unmatched and the reader sees the asterisks or the backticks.
SPAN_RES = (
    _mdutil.INLINE_CODE_RE,
    _mdutil.IMAGE_ONLY_RE,
    # `**bold**`, `*em*`, `[label](target)`
    re.compile(r"\*\*[^*\n]+\*\*"),
    re.compile(r"(?<!\*)\*[^*\n]+\*(?!\*)"),
    re.compile(r"\[[^\]\n]+\]\([^)\n]+\)"),
)
# A wrapped line shorter than this is not worth a break of its own: the tail would carry
# one word. Below it the tool leaves the line to the writer instead of shaving it.
MIN_TAIL = 12
# The one line `--help` shows; `__doc__` is None under `python -O`.
DESCRIPTION = "在分句标点处折行：只插换行，不改字符"


def limit() -> int:
    """The line width the length gate judges, from the book's own configuration."""
    try:
        return int(_config.THRESHOLDS.get("long_line_chars", 160))
    except (TypeError, ValueError):  # a mistyped knob is not a reason to lose the report
        return 160


def _span_masks(line: str) -> list[bool]:
    """One flag per character: inside an inline span that a break would cut in half."""
    mask = [False] * len(line)
    for pattern in SPAN_RES:
        for found in pattern.finditer(line):
            for index in range(found.start(), found.end()):
                mask[index] = True
    return mask


def cut_points(line: str, *, after_sentence: bool = False) -> list[int]:
    """Every offset that is a safe break: just past a clause (or sentence) mark, outside a span."""
    marks = CUT_MARKS + SENTENCE_MARKS if after_sentence else CUT_MARKS
    mask = _span_masks(line)
    return [
        index + 1
        for index, char in enumerate(line)
        if char in marks and not mask[index] and not mask[min(index + 1, len(mask) - 1)]
    ]


def wrap(line: str, width: int, *, after_sentence: bool = False) -> list[str]:
    """`line` split at its marks so no piece is longer than `width`; unchanged if it fits."""
    if len(line) <= width:
        return [line]
    pieces: list[str] = []
    rest = line
    while len(rest) > width:
        points = [
            point for point in cut_points(rest, after_sentence=after_sentence) if point <= width
        ]
        points = [point for point in points if len(rest) - point >= MIN_TAIL] or points
        if not points:
            return [line]  # no safe break this far in: report it, do not guess
        cut = points[-1]
        pieces.append(rest[:cut])
        rest = rest[cut:]
    pieces.append(rest)
    return pieces


def wrappable(line: str) -> bool:
    """Whether a long line may be broken here: prose, and not one list item.

    A list item's soft break is its own unit — `style_rules` reads a list's ending
    punctuation item by item, and a break inside one makes the tail look like an item that
    ends mid-sentence. A long list item is a writing problem, not a layout one, so it is
    reported by the length gate and left alone here.
    """
    return _mdutil.long_line_prose(line) and not _mdutil.LIST_OR_QUOTE_RE.match(line)


def pending(path: str, width: int, *, after_sentence: bool = False) -> list[tuple[int, int, int]]:
    """(line number, length, pieces) for every prose line over `width` in one file."""
    rows: list[tuple[int, int, int]] = []
    for number, line in enumerate(_fsutil.read_text(path).split("\n"), 1):
        if len(line) <= width or not wrappable(line):
            continue
        pieces = wrap(line, width, after_sentence=after_sentence)
        if len(pieces) > 1:
            rows.append((number, len(line), len(pieces)))
    return rows


def rewrapped(text: str, width: int, *, after_sentence: bool = False) -> tuple[str, int]:
    """The text with every wrappable prose line broken; plus how many lines moved."""
    out: list[str] = []
    moved = 0
    for line in text.split("\n"):
        pieces = wrap(line, width, after_sentence=after_sentence) if wrappable(line) else [line]
        if len(pieces) > 1:
            moved += 1
        out.extend(pieces)
    return "\n".join(out), moved


def check(path: str, width: int, *, after_sentence: bool = False) -> tuple[str, int]:
    """The rewrite of one file, refusing it when removing the breaks does not restore it."""
    text = _fsutil.read_text(path)
    rewritten, moved = rewrapped(text, width, after_sentence=after_sentence)
    if rewritten.replace("\n", "") != text.replace("\n", ""):
        raise SystemExit(f"{path}: 折行改变了字符，拒绝写入")
    return rewritten, moved


def chapter_files(only: str | None = None) -> list[str]:
    """The manuscript files the book declares, in reading order; `only` picks one by path or name."""
    files = list(_config.chapter_files(include_cover=False))
    if not only:
        return files
    picked = [path for path in files if only in (path, os.path.basename(path))]
    if not picked:
        raise SystemExit(f"没有这一章：{only}")
    return picked


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument("--write", action="store_true", help="write the breaks, not just report")
    parser.add_argument("--chapter", default="", help="one manuscript file, by path or name")
    parser.add_argument("--width", type=int, default=0, help="line width (default: configured)")
    parser.add_argument(
        "--after-sentence",
        action="store_true",
        help="also break after 。！？ when a line carries no clause mark within the width",
    )
    args = parser.parse_args(argv)
    width = args.width or limit()

    total = 0
    for path in chapter_files(args.chapter):
        rows = pending(path, width, after_sentence=args.after_sentence)
        total += len(rows)
        if not rows:
            continue
        print(f"{os.path.basename(path)}：{len(rows)} 行待折（最长 {max(r[1] for r in rows)} 字）")
        if args.write:
            rewritten, moved = check(path, width, after_sentence=args.after_sentence)
            _fsutil.write_text(path, rewritten)
            print(f"  写入 {moved} 行")
    print(f"超过 {width} 字且可折的正文行：{total}")
    if total and args.write:
        print("改完先跑：scripts/check-content-edit.sh（事实、术语定义、图注引用、论断四问）")
    if args.write:
        return 0
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
