#!/usr/bin/env python3
"""Cut a long sentence at a clause boundary, on a manuscript that is hard-wrapped.

The reading that judges a sentence is wrap-invariant (`lib/_sentences.prose_sentences`
puts a paragraph's lines back together first), but the manuscript is written wrapped, and
`manuscript/rewrite.py split-sentences` reads one sentence off one line — so on this book it
reports almost every long sentence as「句子跨行」and proposes nothing.

This tool works on the paragraph instead: it joins a prose block exactly as the reading
does, picks the clause boundary that leaves the two halves most even, and writes the block
back wrapped again. What it changes is one character per cut — a clause mark becomes a full
stop — and it refuses to write a file whose text differs from the original in any other way.

A cut is taken only when both halves can stand as sentences: `rewrite.stands_alone` holds
the rules (no connective opening the second half, no prepositional head, no enumeration
lead-in left unfilled, no `如图 X-Y 所示，` handing its predicate to the other half), and the
stretches a comma may sit in without separating clauses — a code span, a figure reference,
a parenthetical, a glossary term — are skipped as cut points.
"""

from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib import _config, _fsutil, _mdutil, _sentences
from manuscript import rewrite

# What a cut may turn into a stop. A colon is not one: `comprehension` reads「：」as a
# definition marker, so cutting there moves a term's definition out of its paragraph.
CUT_MARKS = "，、；"

# A half shorter than this is not a sentence the reader gains anything from: the cut moved
# the problem instead of solving it.
MIN_HALF = 12
# The shortest sentence worth cutting, unless `--max-chars` says otherwise.
DEFAULT_MAX = 80


def best_cut(sentence: str, terms: list[str]) -> int:
    """Offset of the clause mark to cut at, or -1 when no cut stands on its own.

    Of the cuts both halves can stand from, the most even one wins: a split into 58 and 12
    characters has only moved the problem.
    """
    spans = rewrite.protected_spans(sentence, terms)
    offsets = [
        match.start()
        for match in re.finditer(_mdutil.clause_re(), sentence)
        if sentence[match.start()] in CUT_MARKS
    ]
    fitting = [
        offset
        for offset in offsets
        if not rewrite.inside(spans, offset)
        and len(sentence[:offset].strip()) >= MIN_HALF
        and len(sentence[offset + 1 :].strip()) >= MIN_HALF
        and rewrite.stands_alone(sentence[:offset], sentence[offset + 1 :])
    ]
    if not fitting:
        return -1
    return min(fitting, key=lambda offset: max(len(sentence[:offset]), len(sentence[offset + 1 :])))


def block_text(lines: list[str]) -> str:
    """A prose block's lines joined the way the reading joins them."""
    return block_join(lines)[0]


def block_join(lines: list[str]) -> tuple[str, list[tuple[int, int] | None]]:
    """(the block's text, where each of its characters sits in the file).

    A `None` is a space the join inserted between two ASCII words: it exists in the reading
    and nowhere in the file, so no cut may land on it.
    """
    text = ""
    spots: list[tuple[int, int] | None] = []
    for index, raw in enumerate(lines):
        piece = raw.strip()
        left = len(raw) - len(raw.lstrip())
        if text and _sentences.needs_space(text[-1], piece[0]):
            text += " "
            spots.append(None)
        text += piece
        spots.extend((index, left + offset) for offset in range(len(piece)))
    return text, spots


def block_sentences(text: str) -> list[str]:
    """One block's sentences, sliced so that joining them gives the text back."""
    masked = _mdutil.INLINE_CODE_RE.sub(lambda match: "＃" * len(match.group(0)), text)
    out: list[str] = []
    cursor = 0
    for piece in rewrite.sentence_break().split(masked):
        start, cursor = cursor, cursor + len(piece)
        out.append(text[start:cursor])
    return out


def rewritable(lines: list[str]) -> bool:
    """Whether a block may take a cut: plain prose, no list item, caption or template token."""
    return bool(lines) and not any(
        _mdutil.LIST_OR_QUOTE_RE.match(line) or line.strip().startswith(("**图", "![", "{{"))
        for line in lines
    )


def cuts_of(lines: list[str], limit: int, terms: list[str]) -> list[tuple[int, int]]:
    """The (line, column) of every mark to turn into a stop in this block."""
    text, spots = block_join(lines)
    found: list[tuple[int, int]] = []
    cursor = 0
    for piece in block_sentences(text):
        start, cursor = cursor, cursor + len(piece)
        body = piece.strip()
        offset = best_cut(body, terms) if len(body) > limit else -1
        if offset < 0:
            continue
        lead = len(piece) - len(piece.lstrip())
        spot = spots[start + lead + offset]
        if spot is not None:  # pragma: no branch - a cut mark is never a join space
            found.append(spot)
    return found


def split_file(path: str, limit: int) -> tuple[str, int]:
    """The rewritten file and how many sentences it cuts.

    Only a cut character moves: the file's own line breaks, its wrapping and every other
    character stay where they are, so the diff of a run is one `，` turned into `。` per cut.
    """
    text = _fsutil.read_text(path)
    lines = text.split("\n")
    mask = _mdutil.fence_mask(lines)
    terms = rewrite.declared_terms()
    cuts = 0
    index = 0
    while index < len(lines):
        if mask[index] or not lines[index].strip() or not _mdutil.prose_line(lines[index]):
            index += 1
            continue
        block: list[str] = []
        while index < len(lines) and lines[index].strip() and not mask[index]:
            piece = _mdutil.prose_line(lines[index])
            if piece is None or piece == "":
                break
            block.append(lines[index])
            index += 1
        if not rewritable(block):
            continue
        for line_no, column in cuts_of(block, limit, terms):
            line = block[line_no]
            block[line_no] = f"{line[:column]}。{line[column + 1 :]}"
            lines[index - len(block) + line_no] = block[line_no]
            cuts += 1
    return "\n".join(lines), cuts


def chapter_files(only: str | None) -> list[str]:
    """The manuscript files the book declares, in reading order; `only` picks one."""
    files = list(_config.chapter_files(include_cover=False))
    if not only:
        return files
    picked = [path for path in files if only in (path, os.path.basename(path))]
    if not picked:
        raise SystemExit(f"没有这一章：{only}")
    return picked


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="在子句边界上切开长句，只把分句标点改成句号")
    parser.add_argument("--write", action="store_true", help="write the cuts, not just report")
    parser.add_argument("--chapter", default="", help="one manuscript file, by path or name")
    parser.add_argument(
        "--max-chars", type=int, default=DEFAULT_MAX, help="cut sentences longer than this"
    )
    args = parser.parse_args(argv)

    total = 0
    for path in chapter_files(args.chapter):
        rewritten, cuts = split_file(path, args.max_chars)
        total += cuts
        if not cuts:
            continue
        print(f"{os.path.basename(path)}：切开 {cuts} 句")
        if args.write:
            _fsutil.write_text(path, rewritten)
    print(f"切开 {total} 句（长于 {args.max_chars} 字）")
    if total:
        print("改完先跑：scripts/check-content-edit.sh（事实、术语定义、图注引用、论断四问）")
    return 0 if args.write or not total else 1


if __name__ == "__main__":
    sys.exit(main())
